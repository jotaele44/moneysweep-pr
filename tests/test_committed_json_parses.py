"""Every committed JSON file parses, and no committed file holds merge-conflict markers.

Validators such as moneysweep.validation.entity_universe_audit read summary files
with a helper that returns {} on a JSON error, so a broken file is silently read
as empty. data/staging/processed/graph/network_summary.json carried committed
git-stash conflict markers from 2026-09-15 until this test was added.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
CONFLICT_MARKER = re.compile(rb"^(<{7}|>{7}) ", re.MULTILINE)


def _tracked(*patterns: str) -> list[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z", "--", *patterns],
            cwd=REPO,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        pytest.skip(f"not a git checkout: {exc}")
        raise AssertionError("unreachable") from exc  # pytest.skip raises
    return [REPO / p.decode() for p in result.stdout.split(b"\0") if p]


def test_every_committed_json_file_parses() -> None:
    broken = []
    for path in _tracked("*.json"):
        if not path.is_file():
            continue
        try:
            json.loads(path.read_bytes() or b"null")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            broken.append(f"{path.relative_to(REPO)}: {exc}")
    assert not broken, "committed JSON that does not parse:\n" + "\n".join(broken)


def test_no_committed_merge_conflict_markers() -> None:
    marked = []
    for path in _tracked():
        if not path.is_file() or path.stat().st_size > 20_000_000:
            continue
        data = path.read_bytes()
        if b"\0" in data[:8192]:
            continue  # binary
        if CONFLICT_MARKER.search(data):
            marked.append(str(path.relative_to(REPO)))
    assert not marked, "files with merge-conflict markers:\n" + "\n".join(marked)
