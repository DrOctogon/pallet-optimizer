"""Carrier integration for live quotes (Phase 6 spec §3-§4).

Layout:
- `types.py`       StoredCredential, CredentialStore protocol, PROVIDERS registry data
- `security.py`    get_org_id (the one org seam) and origin_guard
- `models.py`      quote wire models (spec §4.2-4.3)
- `errors.py`      ProviderError and the error-code set (spec §4.4)
- `credentials.py` FileCredentialStore (task 4)
- `http.py`        allow-listed httpx client, Decimal JSON, token cache (task 5)
- `engine.py`      per-request fan-out with a budget (task 5)
- `providers/`     one adapter per provider (tasks 9-11, gates G-FX/G-LS); `fake` for tests
"""
