"""Security review (review-security.md) I1 + M1 regression tests.

I1: the CSV formula-injection guard must also catch formula prefixes hidden
behind leading whitespace (incl. NBSP / other Unicode spaces) and full-width
look-alikes that spreadsheets normalise (＝ ＋ － ＠).
M1: tightening an over-permissive credentials file must never chmod through a
symlink (it would silently change an unrelated target file's mode).
"""

from __future__ import annotations

import os
import stat

import pytest
from palletopt_api.quotes.credentials import FileCredentialStore
from palletopt_api.routes_history import _guard_cell


@pytest.mark.parametrize(
    "value",
    [
        "=1+1",
        "+1",
        "-1",
        "@SUM(A1)",
        "\t=1",
        "\r=1",
        " =1+1",
        "   +cmd",
        "\u00a0=1+1",  # NBSP
        "\u2003@x",  # em space
        "\uff1d1+1",  # full-width =
        "\uff0b1",  # full-width +
        "\uff0d1",  # full-width -
        "\uff20x",  # full-width @
        " \uff1dHYPERLINK(1)",
    ],
)
def test_guard_cell_defangs_hidden_formula_prefixes(value: str) -> None:
    out = _guard_cell(value)
    assert out.startswith("'"), out
    assert out[1:] == value  # original text preserved after the quote


@pytest.mark.parametrize("value", ["SKU-1", "93101", "fake", "", "1-2", "a=b", "  plain"])
def test_guard_cell_leaves_safe_values_alone(value: str) -> None:
    assert _guard_cell(value) == value


def test_guard_cell_none_is_empty() -> None:
    assert _guard_cell(None) == ""


def test_store_does_not_chmod_through_a_symlink(tmp_path) -> None:
    target = tmp_path / "unrelated.txt"
    target.write_text("{}")
    os.chmod(target, 0o644)
    link = tmp_path / "credentials.json"
    link.symlink_to(target)

    FileCredentialStore(link)

    assert stat.S_IMODE(target.stat().st_mode) == 0o644
