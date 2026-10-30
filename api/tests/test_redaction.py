"""`quotes/http.redact_secrets` (R25): the one shared redaction helper.

Covers the helper in isolation -- the three adapters' and the two
persistence-layer backstops' use of it are covered by
`providers/test_{easypost,usps,fedex}.py`, `test_carriers_test_route.py`,
`test_quotes_api.py` and `test_history_api.py`.
"""

import base64
import json

from palletopt_api.quotes.http import redact_secrets
from palletopt_api.quotes.types import StoredCredential

REDACTED = "[redacted]"


def _cred(**fields) -> StoredCredential:
    secret_fields = frozenset(f for f in ("api_key", "client_secret") if f in fields)
    return StoredCredential(provider="x", environment="test", fields=fields, secret_fields=secret_fields)


def test_raw_secret_value_is_replaced():
    cred = _cred(api_key="EZTK_fake_0000")
    text = redact_secrets("invalid credentials: EZTK_fake_0000", cred)
    assert "EZTK_fake_0000" not in text
    assert REDACTED in text


def test_basic_auth_form_secret_colon_is_replaced():
    cred = _cred(api_key="EZTK_fake_0000")
    b64_form = base64.b64encode(b"EZTK_fake_0000:").decode("ascii")
    text = redact_secrets(f"invalid credentials: Basic {b64_form}", cred)
    assert b64_form not in text
    assert "EZTK_fake_0000" not in text
    assert REDACTED in text


def test_basic_auth_form_user_colon_secret_is_replaced_when_client_id_present():
    cred = _cred(client_id="fedex-client-id-l33t", client_secret="fedex-client-secret-abcdef123456")
    b64_form = base64.b64encode(b"fedex-client-id-l33t:fedex-client-secret-abcdef123456").decode("ascii")
    text = redact_secrets(f"bad credentials: Basic {b64_form}", cred)
    assert b64_form not in text
    assert "fedex-client-secret-abcdef123456" not in text


def test_url_encoded_form_is_replaced():
    cred = _cred(client_secret="fedex client secret!")
    import urllib.parse

    encoded = urllib.parse.quote("fedex client secret!", safe="")
    text = redact_secrets(f"client_secret={encoded}", cred)
    assert encoded not in text
    assert "fedex client secret!" not in text


def test_literal_body_text_with_client_id_and_secret_scrubs_secret_only():
    cred = _cred(client_id="fedex-client-id-l33t", client_secret="fedex-client-secret-abcdef123456")
    body = (
        "grant_type=client_credentials&client_id=fedex-client-id-l33t"
        "&client_secret=fedex-client-secret-abcdef123456"
    )
    text = redact_secrets(f"Invalid client credentials supplied: {body}", cred)
    assert "fedex-client-secret-abcdef123456" not in text


def test_secrets_shorter_than_four_chars_are_not_redacted():
    cred = _cred(api_key="abc")  # < 4 chars: skip (avoid redacting common substrings)
    text = redact_secrets("error with abc in it", cred)
    assert text == "error with abc in it"


def test_idempotent():
    cred = _cred(api_key="EZTK_fake_0000")
    once = redact_secrets("invalid credentials: EZTK_fake_0000", cred)
    twice = redact_secrets(once, cred)
    assert once == twice


def test_none_and_empty_text_tolerated():
    cred = _cred(api_key="EZTK_fake_0000")
    assert redact_secrets(None, cred) is None
    assert redact_secrets("", cred) == ""


def test_no_secret_fields_returns_text_unchanged():
    cred = StoredCredential(provider="x", environment="test", fields={}, secret_fields=frozenset())
    assert redact_secrets("nothing to redact here", cred) == "nothing to redact here"


def test_text_without_any_secret_is_unchanged():
    cred = _cred(api_key="EZTK_fake_0000")
    assert redact_secrets("totally unrelated message", cred) == "totally unrelated message"


# --- defence in depth: FileCredentialStore.record_test ---------------------


def test_record_test_scrubs_message_independently_of_the_adapter(tmp_path):
    """R25 defence in depth: even if an adapter were to regress and raise
    a message that still carries the raw secret, `record_test` must
    scrub it against every secret currently stored for this org before
    it's ever written to `credentials.json`."""
    from palletopt_api.quotes.credentials import FileCredentialStore
    from palletopt_api.quotes.types import LastTest, StoredCredential

    store = FileCredentialStore(tmp_path / "credentials.json")
    secret = "fedex-client-secret-abcdef123456"
    store.put(
        "local",
        "fedex",
        StoredCredential(
            provider="fedex",
            environment="test",
            fields={"client_id": "fedex-client-id-l33t", "client_secret": secret, "account_number": "a1"},
            secret_fields=frozenset({"client_secret"}),
        ),
    )
    store.record_test(
        "local", "fedex", LastTest(ok=False, at="2026-10-29T00:00:00Z", message=f"boom: {secret}")
    )
    last = store.last_test("local", "fedex")
    assert secret not in last.message
    assert "[redacted]" in last.message
    # Only `last_test.message` must never carry it; the store legitimately
    # holds the raw secret in `fields` (credentials.py's own docstring).
    on_disk = json.loads((tmp_path / "credentials.json").read_text(encoding="utf-8"))
    assert secret not in on_disk["local"]["fedex"]["last_test"]["message"]
    assert on_disk["local"]["fedex"]["fields"]["client_secret"] == secret


def test_record_test_scrubs_against_other_providers_secrets_too(tmp_path):
    """\"ALL currently stored secrets\" (R25) -- a message for one provider
    that happens to mention a DIFFERENT provider's stored secret is also
    scrubbed."""
    from palletopt_api.quotes.credentials import FileCredentialStore
    from palletopt_api.quotes.types import LastTest, StoredCredential

    store = FileCredentialStore(tmp_path / "credentials.json")
    other_secret = "EZTK_other_provider_secret_0000"
    store.put(
        "local",
        "easypost",
        StoredCredential(
            provider="easypost",
            environment="test",
            fields={"api_key": other_secret},
            secret_fields=frozenset({"api_key"}),
        ),
    )
    store.record_test(
        "local", "usps", LastTest(ok=False, at="2026-10-29T00:00:00Z", message=f"weird: {other_secret}")
    )
    last = store.last_test("local", "usps")
    assert other_secret not in last.message
