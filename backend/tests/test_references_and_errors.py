"""
References must reach the registry with the candidate, and a duplicate row
is a 409, not a 500.
"""

import json
import sys
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock

import pytest

# ── Pre-patch app.main before any app import ──
_fake_main = ModuleType("app.main")
_fake_main.redis_cache = MagicMock()
_fake_main.db_client = MagicMock()
sys.modules.setdefault("app.main", _fake_main)

from app.db.errors import is_unique_violation
from app.models.governance import CompatibilityMode
from app.models.schema import SchemaDetail, SchemaFormat, SchemaReference
from app.models.validator import SchemaValidateRequest
from app.providers.apicurio import ApicurioError, ApicurioProvider
from app.providers.confluent import ConfluentProvider
from app.services.validator_service import SchemaValidatorService

SHIPMENT = {
    "type": "record",
    "name": "Shipment",
    "namespace": "com.event7",
    "fields": [
        {"name": "id", "type": "string", "doc": "Shipment ID"},
        {"name": "destination", "type": "com.event7.Address", "doc": "Where to"},
    ],
}
ADDRESS_REF = {"name": "com.event7.Address", "subject": "com.event7.Address", "version": 3}


def _service(registered_refs):
    provider = AsyncMock()
    provider.get_schema.return_value = SchemaDetail(
        subject="com.event7.Shipment",
        version=4,
        schema_id=1,
        format=SchemaFormat.AVRO,
        schema_content=SHIPMENT,
        references=[SchemaReference(**r) for r in registered_refs],
    )
    provider.get_compatibility.return_value = CompatibilityMode("BACKWARD")
    provider.check_compatibility.return_value = {"is_compatible": True, "messages": []}
    db = MagicMock()
    db.list_governance_rules.return_value = []
    return SchemaValidatorService(provider=provider, cache=AsyncMock(), db=db, registry_id="r"), provider


def _request(references=None):
    return SchemaValidateRequest(
        subject="com.event7.Shipment",
        schema_content=json.dumps(SHIPMENT),
        references=references or [],
    )


# ── Validator ──


async def test_references_inherited_from_compared_version():
    service, provider = _service([ADDRESS_REF])

    report = await service.validate(_request())

    assert provider.check_compatibility.await_args.args[3] == [ADDRESS_REF]
    assert any("inherited from version 4" in m for m in report.compatibility.messages)


async def test_request_references_win():
    service, provider = _service([ADDRESS_REF])
    explicit = [{"name": "com.event7.Address", "subject": "com.event7.Address", "version": 7}]

    report = await service.validate(_request(explicit))

    assert provider.check_compatibility.await_args.args[3] == explicit
    assert not any("inherited" in m for m in report.compatibility.messages)


async def test_no_references_sends_none():
    service, provider = _service([])

    await service.validate(_request())

    assert provider.check_compatibility.await_args.args[3] is None


# ── Providers ──


async def test_confluent_sends_references():
    p = ConfluentProvider("https://sr.example")
    p._request = AsyncMock(return_value={"is_compatible": True})

    await p.check_compatibility("s", SHIPMENT, "AVRO", [ADDRESS_REF])

    assert p._request.await_args.kwargs["json"]["references"] == [ADDRESS_REF]


async def test_confluent_omits_empty_references():
    p = ConfluentProvider("https://sr.example")
    p._request = AsyncMock(return_value={"is_compatible": True})

    await p.check_compatibility("s", SHIPMENT)

    assert "references" not in p._request.await_args.kwargs["json"]


def _apicurio():
    p = ApicurioProvider.__new__(ApicurioProvider)
    p._post = AsyncMock(return_value={"version": "2"})
    return p


async def test_apicurio_with_references_uses_native_dry_run():
    p = _apicurio()

    result = await p.check_compatibility("com.event7.Shipment", SHIPMENT, "AVRO", [ADDRESS_REF])

    assert result["is_compatible"] is True
    call = p._post.await_args
    assert call.args[0].endswith("/artifacts/com.event7.Shipment/versions")
    assert call.kwargs["params"] == {"dryRun": "true"}
    assert call.kwargs["json"]["content"]["references"] == [
        {
            "groupId": "default",
            "artifactId": "com.event7.Address",
            "version": "3",
            "name": "com.event7.Address",
        }
    ]


async def test_apicurio_dry_run_rule_violation_is_incompatible():
    p = _apicurio()
    p._post.side_effect = ApicurioError(409, "API error: Incompatible artifact")

    result = await p.check_compatibility("s", SHIPMENT, "AVRO", [ADDRESS_REF])

    assert result["is_compatible"] is False
    assert "Incompatible artifact" in result["messages"][0]


async def test_apicurio_without_references_keeps_ccompat():
    p = _apicurio()
    p._post.return_value = {"is_compatible": True}

    await p.check_compatibility("s", SHIPMENT)

    assert "/compatibility/subjects/s/versions" in p._post.await_args.args[0]


# ── Duplicate detection ──


class _Psycopg2LikeError(Exception):
    pgcode = "23505"


class _PostgrestLikeError(Exception):
    code = "23505"


class _OtherDbError(Exception):
    pgcode = "23503"


@pytest.mark.parametrize(
    "exc, expected",
    [
        (_Psycopg2LikeError(), True),
        (_PostgrestLikeError(), True),
        (_OtherDbError(), False),
        (ValueError("x"), False),
    ],
)
def test_is_unique_violation(exc, expected):
    assert is_unique_violation(exc) is expected
