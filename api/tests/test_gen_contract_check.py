"""Tests for `scripts/gen_contract.py --check` (task A3, R34/API-I1):

A stale `docs/contract/` file must fail loudly with a message telling
the reader to run the generator, not just a bare equality assertion.
`test_contract_v4.py` already catches drift for the v4 example two
different ways; this module adds the `--check` mode itself (which
walks *every* contract artifact the script owns, in memory, never
writing to disk unless asked) and makes sure its failure message names
`scripts/gen_contract.py`.

`scripts/` is not a package (no `__init__.py`, not on `sys.path` and
not under `testpaths`), so the module is loaded by file path -- the
same technique `solver/tests/test_oracle.py` et al. use for their own
helper directory, except via `importlib.util.spec_from_file_location`
so this test never mutates `sys.path` for the rest of the suite.
"""

import copy
import importlib.util
import json
from pathlib import Path

GEN_CONTRACT_PATH = Path(__file__).resolve().parent.parent.parent / "scripts" / "gen_contract.py"


def _load_gen_contract():
    spec = importlib.util.spec_from_file_location("gen_contract", GEN_CONTRACT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_committed_contract_files_are_fresh():
    """The committed `docs/contract/` files must already match what
    `build_artifacts()` would write -- the same guarantee
    `test_contract_v4.py` makes for v4 alone, generalised to every
    contract file this script owns (v1-v4, the catalogs, vehicle v1).
    """
    gen_contract = _load_gen_contract()
    artifacts = gen_contract.build_artifacts()
    problems = gen_contract.check_artifacts(artifacts)
    assert not problems, "docs/contract/ is stale -- run scripts/gen_contract.py:\n" + "\n".join(
        f"{path}: {diffs}" for path, diffs in problems.items()
    )


def test_check_artifacts_detects_a_stale_file(tmp_path):
    """Sabotage-equivalent proof that `check_artifacts` isn't a no-op:
    feed it a deliberately wrong committed file (a tmp copy, never the
    real `docs/contract/`) shaped exactly like API-C1's own staleness
    (an extra `meta.plans_tried` entry nobody regenerated for), and
    confirm it reports a diff instead of silently agreeing.
    """
    gen_contract = _load_gen_contract()
    artifacts = gen_contract.build_artifacts()
    real_path, fresh = next(
        (p, obj) for p, obj in artifacts.items() if isinstance(obj, dict) and "meta" in obj
    )

    stale = copy.deepcopy(fresh)
    stale["meta"]["plans_tried"] = [*stale["meta"].get("plans_tried", []), "bogus/plan"]
    stale_path = tmp_path / real_path.name
    stale_path.write_text(json.dumps(stale), encoding="utf-8")

    problems = gen_contract.check_artifacts({stale_path: fresh})
    assert stale_path in problems
    assert problems[stale_path]  # non-empty diff summary
    assert any("plans_tried" in line for line in problems[stale_path])


def test_check_artifacts_agrees_when_file_matches(tmp_path):
    gen_contract = _load_gen_contract()
    fresh = {"a": 1, "b": [1, 2, 3]}
    path = tmp_path / "fresh.json"
    path.write_text(json.dumps(fresh), encoding="utf-8")
    assert gen_contract.check_artifacts({path: fresh}) == {}


def test_check_artifacts_reports_a_missing_file(tmp_path):
    gen_contract = _load_gen_contract()
    missing_path = tmp_path / "does-not-exist.json"
    problems = gen_contract.check_artifacts({missing_path: {"a": 1}})
    assert missing_path in problems
    assert problems[missing_path]


def test_main_check_mode_exits_0_when_committed_files_are_fresh():
    gen_contract = _load_gen_contract()
    assert gen_contract.main(["--check"]) == 0


def test_main_check_mode_fails_with_a_message_naming_the_generator(tmp_path, monkeypatch, capsys):
    """R34/API-I1's literal requirement: a stale example fails with a
    message that says to run `scripts/gen_contract.py`.
    """
    gen_contract = _load_gen_contract()
    stale_path = tmp_path / "stale.json"
    stale_path.write_text(json.dumps({"a": 1}), encoding="utf-8")
    monkeypatch.setattr(gen_contract, "build_artifacts", lambda: {stale_path: {"a": 2}})

    exit_code = gen_contract.main(["--check"])

    assert exit_code == 1
    out = capsys.readouterr().out
    assert "scripts/gen_contract.py" in out


def test_main_without_check_still_writes_files(tmp_path, monkeypatch):
    """`main()` with no flags keeps its original write behaviour
    (idempotent, same files `build_artifacts()` reports as fresh above)
    -- this test redirects every `*_PATH` constant into `tmp_path` so it
    never touches the real `docs/contract/`.
    """
    gen_contract = _load_gen_contract()
    monkeypatch.setattr(gen_contract, "CONTRACT_DIR", tmp_path)
    artifacts = gen_contract.build_artifacts()
    redirected = {}
    for name in dir(gen_contract):
        if not name.endswith("_PATH"):
            continue
        original = getattr(gen_contract, name)
        if original in artifacts:
            new_path = tmp_path / original.name
            monkeypatch.setattr(gen_contract, name, new_path)
            redirected[new_path] = artifacts[original]

    exit_code = gen_contract.main([])

    assert exit_code == 0
    for path, expected in redirected.items():
        assert json.loads(path.read_text(encoding="utf-8")) == expected
