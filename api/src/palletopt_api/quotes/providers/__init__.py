"""Lazy provider registry (spec §4.1, C10).

`load_provider(name)` imports an adapter module only when it's needed, so
an adapter that hasn't been built yet (a gated one) never breaks import.
The `fake` provider is only loadable when PALLETOPT_QUOTES_FAKE=1.
"""

import importlib
import importlib.util
import os

_MODULES: dict[str, tuple[str, str]] = {
    "easypost": ("palletopt_api.quotes.providers.easypost", "EasyPostProvider"),
    "usps": ("palletopt_api.quotes.providers.usps", "UspsProvider"),
    "fedex": ("palletopt_api.quotes.providers.fedex", "FedExProvider"),
    "loadsmart": ("palletopt_api.quotes.providers.loadsmart", "LoadsmartProvider"),
    "fake": ("palletopt_api.quotes.providers.fake", "FakeProvider"),
}


def fake_enabled() -> bool:
    return os.environ.get("PALLETOPT_QUOTES_FAKE") == "1"


def is_available(name: str) -> bool:
    """True when the adapter module exists and (for `fake`) is enabled."""
    if name not in _MODULES:
        return False
    if name == "fake" and not fake_enabled():
        return False
    module_name, _ = _MODULES[name]
    return importlib.util.find_spec(module_name) is not None


def load_provider(name: str) -> object:
    """An adapter instance; raises KeyError for unknown/unavailable names."""
    if not is_available(name):
        raise KeyError(name)
    module_name, class_name = _MODULES[name]
    module = importlib.import_module(module_name)
    return getattr(module, class_name)()
