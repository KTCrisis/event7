"""
check_compatibility (Confluent and Apicurio) must test against every version the
subject's level requires, not only the latest one.
"""

from unittest.mock import AsyncMock

import pytest

from app.providers.confluent import ConfluentAPIError, ConfluentProvider

SCHEMA = {"type": "record", "name": "T", "fields": [{"name": "a", "type": "string"}]}


@pytest.fixture
def provider():
    return ConfluentProvider("https://sr.example")


async def test_uses_all_versions_endpoint(provider):
    provider._request = AsyncMock(return_value={"is_compatible": True})

    result = await provider.check_compatibility("orders-value", SCHEMA)

    assert result.is_compatible is True
    provider._request.assert_awaited_once()
    method, path = provider._request.await_args.args
    assert method == "POST"
    assert path == "/compatibility/subjects/orders-value/versions?verbose=true"
    assert "latest" not in path


async def test_incompatible_messages_are_kept(provider):
    provider._request = AsyncMock(
        return_value={"is_compatible": False, "messages": ["READER_FIELD_MISSING_DEFAULT_VALUE"]}
    )

    result = await provider.check_compatibility("orders-value", SCHEMA)

    assert result.is_compatible is False
    assert result.messages == ["READER_FIELD_MISSING_DEFAULT_VALUE"]


async def test_falls_back_to_latest_when_endpoint_unknown(provider):
    provider._request = AsyncMock(
        side_effect=[ConfluentAPIError(404, "Not Found"), {"is_compatible": True}]
    )

    result = await provider.check_compatibility("orders-value", SCHEMA)

    assert result.is_compatible is True
    assert provider._request.await_count == 2
    assert provider._request.await_args_list[1].args[1].endswith("/versions/latest?verbose=true")
    assert "transitive compatibility was not verified" in result.messages[0]


@pytest.mark.parametrize("code", [40401, 42201, 401, 0])
async def test_registry_errors_do_not_fall_back(provider, code):
    provider._request = AsyncMock(side_effect=ConfluentAPIError(code, "boom"))

    result = await provider.check_compatibility("orders-value", SCHEMA)

    assert result.is_compatible is False
    provider._request.assert_awaited_once()


async def test_apicurio_uses_all_versions_endpoint():
    from app.providers.apicurio import ApicurioProvider

    p = ApicurioProvider.__new__(ApicurioProvider)
    p._post = AsyncMock(return_value={"is_compatible": False})

    result = await p.check_compatibility("orders-value", SCHEMA)

    assert result["is_compatible"] is False
    path = p._post.await_args.args[0]
    assert path.endswith("/compatibility/subjects/orders-value/versions?verbose=true")
