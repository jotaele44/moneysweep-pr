from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from tools.check_gui_contract_binding import (
    CONTRACT,
    binding,
    canonical_path,
    covered,
    main,
    watched_paths,
)

REPO = Path(__file__).resolve().parents[1]
WORKFLOW = REPO / ".github" / "workflows" / "gui-backend-parity-local.yml"

DISCOVERY = {
    "backend_roots": ["server/backend", "./desktop/"],
    "frontend_roots": ["dashboard/src"],
    "route_files": ["dashboard/src/App.jsx"],
    "navigation_files": [],
    "existing_gui_capability_manifests": [".federation/gui-capabilities.json"],
}


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def _commit(root: Path, files: dict[str, str], message: str) -> str:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _contract(source: str, discovery: dict | None = None) -> str:
    body = {"source_commit": source, "discovery": discovery or DISCOVERY, "note": "caf\u00e9"}
    return json.dumps(body, indent=2, ensure_ascii=True) + "\n"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "config", "user.email", "test@example.invalid")
    _git(tmp_path, "config", "user.name", "test")
    _git(tmp_path, "config", "commit.gpgsign", "false")
    _commit(tmp_path, {"server/backend/app.py": "x = 1\n", "README.md": "r\n"}, "base")
    return tmp_path


def _bind(repo: Path, source: str, discovery: dict | None = None) -> None:
    _commit(repo, {CONTRACT.as_posix(): _contract(source, discovery)}, "pin")


def _load(repo: Path) -> dict:
    return json.loads((repo / CONTRACT).read_text(encoding="utf-8"))


def test_exact_binding_passes(repo: Path) -> None:
    head = _git(repo, "rev-parse", "HEAD")
    (repo / CONTRACT).parent.mkdir(parents=True, exist_ok=True)
    (repo / CONTRACT).write_text(_contract(head), encoding="utf-8")
    assert binding(repo, _load(repo)) == ("EXACT", [])


def test_unwatched_changes_after_source_keep_binding_clean(repo: Path) -> None:
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)  # the contract itself is not a watched path
    _commit(repo, {"README.md": "changed\n", "docs/x.md": "d\n"}, "docs")
    assert binding(repo, _load(repo)) == ("ANCESTOR_CLEAN", [])
    assert main(["--root", str(repo)]) == 0


def test_watched_change_after_source_is_stale(repo: Path, capsys) -> None:
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    _commit(repo, {"server/backend/app.py": "x = 2\n", "desktop/a/b.js": "b\n"}, "code")
    assert binding(repo, _load(repo)) == (
        "ANCESTOR_STALE",
        ["desktop/a/b.js", "server/backend/app.py"],
    )
    assert main(["--root", str(repo)]) == 1
    err = capsys.readouterr().err
    assert "server/backend/app.py" in err and "--repin" in err


def test_capability_manifest_is_watched(repo: Path) -> None:
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    _commit(repo, {".federation/gui-capabilities.json": "{}\n"}, "manifest")
    assert binding(repo, _load(repo))[0] == "ANCESTOR_STALE"


def test_source_that_is_not_an_ancestor_fails(repo: Path) -> None:
    _git(repo, "checkout", "-q", "-b", "side")
    side = _commit(repo, {"README.md": "side\n"}, "side")
    _git(repo, "checkout", "-q", "main")
    _bind(repo, side)
    assert binding(repo, _load(repo)) == ("NOT_ANCESTOR", [])


@pytest.mark.parametrize(
    ("source", "relation"),
    [
        ("not-a-sha", "INVALID_SOURCE_COMMIT"),
        ("ABCDEF" + "0" * 34, "INVALID_SOURCE_COMMIT"),
        ("0" * 40, "SOURCE_COMMIT_MISSING"),
    ],
)
def test_malformed_or_missing_source_fails(repo: Path, source: str, relation: str) -> None:
    _bind(repo, source)
    assert binding(repo, _load(repo)) == (relation, [])
    assert main(["--root", str(repo)]) == 1


def test_paths_normalise_like_the_hub_auditor() -> None:
    assert canonical_path("./desktop/") == "desktop"
    assert canonical_path("dashboard//src") == "dashboard/src"
    assert canonical_path("dashboard\\src") == "dashboard/src"
    assert canonical_path("/abs") is None
    assert canonical_path("../outside") is None
    assert canonical_path("C:/x") is None
    assert canonical_path("") is None
    assert watched_paths({"discovery": DISCOVERY}) == [
        ".federation/gui-capabilities.json",
        "dashboard/src",
        "dashboard/src/App.jsx",
        "desktop",
        "server/backend",
    ]
    assert covered("desktop/x.js", ["desktop"])
    assert not covered("desktop-other/x.js", ["desktop"])
    assert covered("anything.txt", ["."])


def test_repin_sets_head_and_keeps_the_rest_of_the_file(repo: Path) -> None:
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    head = _commit(repo, {"server/backend/app.py": "x = 3\n"}, "code")
    before = (repo / CONTRACT).read_text(encoding="utf-8")
    assert main(["--root", str(repo), "--repin"]) == 0
    after = (repo / CONTRACT).read_text(encoding="utf-8")
    assert after == before.replace(source, head)
    assert "caf\\u00e9" in after and after.endswith("}\n")
    _git(repo, "commit", "-q", "-am", "repin")
    assert binding(repo, _load(repo)) == ("ANCESTOR_CLEAN", [])


def test_repin_refuses_with_uncommitted_watched_change(repo: Path, capsys) -> None:
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    (repo / "server/backend/app.py").write_text("x = 4\n", encoding="utf-8")
    (repo / "dashboard/src").mkdir(parents=True)
    (repo / "dashboard/src/new.jsx").write_text("n\n", encoding="utf-8")
    assert main(["--root", str(repo), "--repin"]) == 1
    assert _load(repo)["source_commit"] == source
    err = capsys.readouterr().err
    assert "dashboard/src/new.jsx" in err and "server/backend/app.py" in err


def test_watched_file_moved_out_of_watched_paths_is_stale(repo: Path, capsys) -> None:
    # With rename detection on, `git diff --name-only` names only the destination.
    _git(repo, "config", "diff.renames", "true")
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    _git(repo, "mv", "server/backend/app.py", "app.py")
    _git(repo, "commit", "-q", "-m", "move out")
    assert binding(repo, _load(repo)) == ("ANCESTOR_STALE", ["server/backend/app.py"])
    assert main(["--root", str(repo)]) == 1
    assert "server/backend/app.py" in capsys.readouterr().err


def test_repin_refuses_with_staged_move_out_of_watched_paths(repo: Path, capsys) -> None:
    _git(repo, "config", "diff.renames", "true")
    source = _git(repo, "rev-parse", "HEAD")
    _bind(repo, source)
    _git(repo, "mv", "server/backend/app.py", "app.py")
    assert main(["--root", str(repo), "--repin"]) == 1
    assert _load(repo)["source_commit"] == source
    assert "server/backend/app.py" in capsys.readouterr().err


def test_unreadable_contract_is_a_usage_error(tmp_path: Path) -> None:
    assert main(["--root", str(tmp_path)]) == 2


def _filtered(path: str, filters: list[str]) -> bool:
    """Whether a path filter of the form ``a/b`` or ``a/b/**`` matches ``path``."""
    for item in filters:
        if item.endswith("/**"):
            prefix = item[: -len("/**")]
            if path == prefix or path.startswith(prefix + "/"):
                return True
        elif item == path:
            return True
    return False


def test_workflow_paths_cover_every_watched_path_of_the_real_contract() -> None:
    contract = json.loads((REPO / CONTRACT).read_text(encoding="utf-8"))
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    triggers = workflow.get("on", workflow.get(True))
    for event in ("pull_request", "push"):
        filters = triggers[event]["paths"]
        for path in watched_paths(contract):
            assert _filtered(path, filters), (event, path)
        for path in (
            CONTRACT.as_posix(),
            "tools/check_gui_contract_binding.py",
            ".github/workflows/gui-backend-parity-local.yml",
        ):
            assert path in filters, (event, path)
    assert triggers["push"]["branches"] == ["main"]
