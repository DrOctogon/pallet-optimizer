"""`/api/carriers...` (Phase 6 spec §3.3): connect, test and disconnect carrier accounts. Filled by task 4.

`POST /api/carriers/{provider}/test` is explicitly out of scope here per
controller ruling R1 (`task0-interfaces.md`): it needs Task 5's HTTP
client and token cache, and is built by Task 7.

No response here ever contains a secret value: `GET` shows only the
last 4 characters of the hint field, and `PUT`'s response is the same
shaped row as `GET` -- never an echo of what was submitted.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from .quotes.credentials import FileCredentialStore
from .quotes.models import CarrierLastTest, CarrierPut, CarrierStatus
from .quotes.security import DEFAULT_ALLOWED_ORIGINS, get_org_id, origin_guard
from .quotes.types import ProviderInfo, StoredCredential, provider_infos

router = APIRouter(prefix="/api", tags=["carriers"])


def _origin_guard_lenient(request: Request) -> None:
    """A relaxed Origin check for `GET /api/carriers` only.

    Spec §3.3's guard is default-deny for "the carriers routes", but a
    same-origin `fetch` doesn't always send `Origin` on a simple GET (no
    custom headers, no preflight) -- browsers vary. Rejecting a GET with
    no Origin header at all would break the normal web client. So GET
    accepts a *missing* Origin, but still rejects a *present* foreign or
    `null` Origin. `PUT`/`DELETE` always use the strict `origin_guard`
    from `quotes/security.py` (this file isn't allowed to change that
    module -- see task-4-report.md for the deviation note).
    """
    origin = request.headers.get("origin")
    if origin is None:
        return
    allowed = getattr(request.app.state, "allowed_origins", frozenset(DEFAULT_ALLOWED_ORIGINS))
    if origin == "null" or origin not in allowed:
        raise HTTPException(status_code=403, detail={"error": "forbidden_origin"})


def _get_credential_store(request: Request) -> FileCredentialStore:
    """One `FileCredentialStore` per app, built lazily from
    `app.state.credentials_path` and cached on `app.state` (so every
    request reuses it instead of re-checking file permissions)."""
    store = getattr(request.app.state, "credential_store", None)
    if store is None:
        store = FileCredentialStore(request.app.state.credentials_path)
        request.app.state.credential_store = store
    return store


def _provider_infos(request: Request) -> dict[str, ProviderInfo]:
    return provider_infos(request.app.state.quotes_fake)


def _carrier_status(org_id: str, info: ProviderInfo, store: FileCredentialStore) -> CarrierStatus:
    stored = store.get(org_id, info.name)
    last_test = store.last_test(org_id, info.name)
    hint_raw = stored.fields.get(info.hint_field) if stored else None
    return CarrierStatus(
        provider=info.name,
        label=info.label,
        modes=list(info.modes),
        connected=stored is not None,
        environment=stored.environment if stored else None,
        hint=hint_raw[-4:] if hint_raw else None,
        fields_set=sorted(stored.fields) if stored else [],
        last_test=CarrierLastTest(ok=last_test.ok, at=last_test.at, message=last_test.message)
        if last_test
        else None,
        gates=dict(info.gated_modes),
        help_text=info.help_text,
        signup_url=info.signup_url,
    )


def _unprocessable(errors: list[dict]) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": errors})


@router.get("/carriers", dependencies=[Depends(_origin_guard_lenient)])
def list_carriers(request: Request, org_id: str = Depends(get_org_id)) -> list[CarrierStatus]:
    store = _get_credential_store(request)
    infos = _provider_infos(request)
    return [_carrier_status(org_id, info, store) for info in infos.values()]


@router.put("/carriers/{provider}", dependencies=[Depends(origin_guard)])
def put_carrier(
    provider: str, body: CarrierPut, request: Request, org_id: str = Depends(get_org_id)
) -> CarrierStatus:
    infos = _provider_infos(request)
    info = infos.get(provider)
    if info is None:
        raise HTTPException(status_code=404, detail={"error": "unknown_provider"})

    unknown_fields = sorted(set(body.fields) - set(info.fields))
    if unknown_fields:
        return _unprocessable(
            [
                {
                    "loc": ["body", "fields", name],
                    "msg": f"{provider!r} has no field named {name!r}",
                    "type": "value_error",
                }
                for name in unknown_fields
            ]
        )

    store = _get_credential_store(request)
    existing = store.get(org_id, provider)
    merged = dict(existing.fields) if existing else {}
    for name, value in body.fields.items():
        # A secret left blank (write-only field, round-tripped from the
        # UI unseen) keeps whatever is already stored; everything else,
        # including a deliberately blanked non-secret field, is applied.
        if name in info.secret_fields and value == "":
            continue
        merged[name] = value

    missing_required = [name for name in info.required_fields if not merged.get(name)]
    if missing_required:
        return _unprocessable(
            [
                {"loc": ["body", "fields", name], "msg": "field required", "type": "value_error.missing"}
                for name in missing_required
            ]
        )

    cred = StoredCredential(
        provider=provider,
        environment=body.environment,
        fields=merged,
        secret_fields=info.secret_fields,
    )
    store.put(org_id, provider, cred)
    return _carrier_status(org_id, info, store)


@router.delete("/carriers/{provider}", status_code=204, dependencies=[Depends(origin_guard)])
def delete_carrier(provider: str, request: Request, org_id: str = Depends(get_org_id)) -> None:
    # Idempotent: deleting an already-disconnected (or unknown) provider
    # is still a 204, never a 404.
    store = _get_credential_store(request)
    store.delete(org_id, provider)
