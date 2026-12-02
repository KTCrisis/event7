# Validator: references sent with the candidate

- **Problem.** The validator accepted `references` in the request and never passed them to the registry. A candidate using a referenced type was rejected as "invalid schema", so every schema with references got FAIL.
- **Decision.** `check_compatibility` takes `references`. The request's references win; without any, the validator reuses those of the version it compares to and says so in the report.
- **Apicurio.** Its ccompat compatibility endpoint does not resolve references (3.3.3: a registered schema sent back with its own references is refused). With references the adapter does a native dry run (`POST .../versions?dryRun=true`): rules applied, nothing persisted. Without references it keeps ccompat.
- **Why not dry run everywhere.** Smallest change: the ccompat path is the one already in use and tested; the dry run also applies validity rules, a wider behaviour change to decide separately.
- **Where.** `backend/app/services/validator_service.py` (`_resolve_references`), `backend/app/providers/{base,confluent,apicurio}.py`, `backend/tests/test_references_and_errors.py`. Confluent path not exercised against a real Confluent registry.
