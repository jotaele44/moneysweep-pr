#!/usr/bin/env python3
"""Fail when the GUI backend contract's ``source_commit`` no longer covers HEAD.

``.federation/gui_backend_contract.json`` names the commit it was audited at
(``source_commit``). The federation auditor in thehub-pr
(``federation-audit/src/federation_audit/gitrefs.py`` and
``parity_ancestry.contract_commit_relation``) accepts that binding for a later
commit only when ``source_commit`` is that commit or one of its ancestors and no
watched path changed in between. The watched paths are the contract's
``discovery`` ``backend_roots``, ``frontend_roots``, ``route_files``,
``navigation_files`` and ``existing_gui_capability_manifests``. Otherwise the
auditor reports ``CONTRACT_SHA_DRIFT`` (P0) and the repository is BLOCKED.

The diffs here run with ``--no-renames``, so a renamed file counts under its old
name as well as its new one: moving a watched file out of the watched paths is a
watched change. That is stricter than the auditor, whose diff lists only the new
name.

This tool applies the same rule locally and in CI
(``.github/workflows/gui-backend-parity-local.yml``). On a pull request CI checks
out the merge commit, so the binding is tested as it will be after the merge.

When a change touches a watched path, re-pin in a commit of its own::

    git commit ...                                    # the change itself
    python3 tools/check_gui_contract_binding.py --repin
    git commit .federation/gui_backend_contract.json  # the contract only

The contract file is not a watched path, so the re-pin commit keeps the binding
clean. Merge ``main`` into the branch before re-pinning if ``main`` has moved.

Exit status: 0 when the binding holds, 1 when it does not, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import posixpath
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

CONTRACT = Path(".federation/gui_backend_contract.json")
DISCOVERY_KEYS = (
    "backend_roots",
    "frontend_roots",
    "route_files",
    "navigation_files",
    "existing_gui_capability_manifests",
)
_SHA_RE = re.compile(r"[0-9a-f]{40}")
_DRIVE = re.compile(r"^[A-Za-z]:")


def _git(root: Path, *args: str) -> str | None:
    """Return git's stripped output, or None when git fails."""
    try:
        return subprocess.check_output(
            ["git", "-C", str(root), *args], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def canonical_path(value: Any) -> str | None:
    """The path as ``git diff --name-only`` prints it; None if it leaves the repo."""
    text = str(value).strip().replace("\\", "/")
    if not text or text.startswith("/") or _DRIVE.match(text):
        return None
    path = posixpath.normpath(text)
    if path == ".." or path.startswith("../"):
        return None
    return path


def watched_paths(contract: dict[str, Any]) -> list[str]:
    """The audited source paths that the contract's ``discovery`` block declares."""
    discovery = contract.get("discovery", {})
    raw: list[Any] = [item for key in DISCOVERY_KEYS for item in discovery.get(key, [])]
    return sorted({path for path in map(canonical_path, raw) if path is not None})


def covered(name: str, watched: Iterable[str]) -> bool:
    return any(raw == "." or name == raw or name.startswith(raw + "/") for raw in watched)


def binding(root: Path, contract: dict[str, Any]) -> tuple[str, list[str]]:
    """Return the relation of ``source_commit`` to HEAD and the stale watched paths."""
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        return "NO_HEAD", []
    source = str(contract.get("source_commit", ""))
    if not _SHA_RE.fullmatch(source):
        return "INVALID_SOURCE_COMMIT", []
    if _git(root, "cat-file", "-e", source + "^{commit}") is None:
        return "SOURCE_COMMIT_MISSING", []
    if source == head:
        return "EXACT", []
    if _git(root, "merge-base", "--is-ancestor", source, head) is None:
        return "NOT_ANCESTOR", []
    changed = _git(root, "diff", "--no-renames", "--name-only", f"{source}..{head}")
    if changed is None:
        return "ANCESTOR_STALE", ["<unable-to-diff>"]
    watched = watched_paths(contract)
    stale = sorted(name for name in changed.splitlines() if covered(name, watched))
    return ("ANCESTOR_STALE", stale) if stale else ("ANCESTOR_CLEAN", [])


def dirty_watched(root: Path, contract: dict[str, Any]) -> list[str]:
    """Watched paths with uncommitted or untracked changes."""
    names: set[str] = set()
    for args in (
        ("diff", "--no-renames", "--name-only", "HEAD"),
        ("diff", "--cached", "--no-renames", "--name-only", "HEAD"),
        ("ls-files", "--others", "--exclude-standard"),
    ):
        out = _git(root, *args)
        if out is None:
            return ["<unable-to-inspect-worktree>"]
        names.update(out.splitlines())
    watched = watched_paths(contract)
    return sorted(name for name in names if covered(name, watched))


def _write_contract(path: Path, contract: dict[str, Any]) -> None:
    # The repository's form: 2-space indent, ASCII escapes, trailing newline.
    path.write_text(json.dumps(contract, indent=2, ensure_ascii=True) + "\n", encoding="utf-8")


def repin(root: Path, path: Path, contract: dict[str, Any]) -> int:
    dirty = dirty_watched(root, contract)
    if dirty:
        print(
            "refusing to re-pin: watched paths have uncommitted changes, so HEAD does "
            "not hold them. Commit them first: " + ", ".join(dirty),
            file=sys.stderr,
        )
        return 1
    head = _git(root, "rev-parse", "HEAD")
    if head is None:
        print("refusing to re-pin: no HEAD commit", file=sys.stderr)
        return 1
    previous = contract.get("source_commit")
    contract["source_commit"] = head
    _write_contract(path, contract)
    print(f"source_commit: {previous} -> {head}")
    print(f"Commit {path.as_posix()} on its own; it is not a watched path.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path("."), help="repository root")
    parser.add_argument(
        "--repin",
        action="store_true",
        help="set source_commit to HEAD (refused while watched paths are uncommitted)",
    )
    args = parser.parse_args(argv)
    root = args.root
    path = root / CONTRACT
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"cannot read {CONTRACT.as_posix()}: {exc}", file=sys.stderr)
        return 2
    if args.repin:
        return repin(root, path, contract)
    relation, stale = binding(root, contract)
    source = contract.get("source_commit")
    if relation in {"EXACT", "ANCESTOR_CLEAN"}:
        print(f"gui contract binding: PASS ({relation}, source_commit {source})")
        return 0
    print(f"gui contract binding: FAIL ({relation}, source_commit {source})", file=sys.stderr)
    for name in stale:
        print(f"  watched path changed since source_commit: {name}", file=sys.stderr)
    print(
        "Commit the change, then run `python3 tools/check_gui_contract_binding.py "
        "--repin` and commit the contract on its own (merge main first if it moved).",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
