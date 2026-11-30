"""Exit-status contract for scripts/download_subawards.py.

An empty USAspending slice is expected for the earliest window (little subaward
data exists before FFATA reporting began, FY2008-FY2010) and must not fail the
run. A failed request must, on any page, and must not overwrite earlier output.
All network is mocked.
"""

from __future__ import annotations

import logging
import sys

import pytest

import scripts.download_subawards as sub

EARLY = sub.TIME_WINDOWS[0]["start_date"]


def _row(award_id: str) -> dict:
    return {
        "Sub-Award ID": award_id,
        "Sub-Awardee Name": "PR VENDOR",
        "Sub-Award Amount": "1000",
        "Sub-Award Date": "2020-01-15",
        "Prime Award ID": "PRIME-1",
        "Prime Recipient Name": "PR PRIME",
        "Awarding Agency": "Department of Example",
        "Place of Performance State Code": "PR",
        "Description": "test",
    }


def _page(rows: list[dict], has_next: bool = False) -> dict:
    return {"results": rows, "page_metadata": {"hasNext": has_next}}


def _slice(payload: dict) -> tuple[str, str]:
    start = payload["filters"]["time_period"][0]["start_date"]
    group = "grants" if payload["filters"]["award_type_codes"] == sub.GRANT_TYPE_CODES else "c"
    return start, group


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(sub, "setup_logging", lambda name: logging.getLogger(name))
    monkeypatch.setattr(sub, "_session", lambda: _DummySession())


class _DummySession:
    def close(self) -> None:
        pass


def _install(monkeypatch, respond):
    def fake_fetch(session, payload, logger):
        return respond(_slice(payload), payload["page"])

    monkeypatch.setattr(sub, "_fetch_page", fake_fetch)


def _rows_for(start: str, group: str) -> list[dict]:
    return [_row(f"{start}-{group}")]


def test_empty_early_slice_is_a_warning_not_an_error(tmp_path, offline, monkeypatch):
    def respond(key, page):
        start, group = key
        return _page([] if start == EARLY else _rows_for(start, group))

    _install(monkeypatch, respond)
    summary = sub._run(root=tmp_path, force=True)

    assert summary["errors"] == []
    assert summary["warnings"] == [
        "subawards_grants_2000f2009.csv: no results",
        "subawards_contracts_2000f2009.csv: no results",
    ]
    assert summary["status"] == "OK"
    assert summary["master_rows"] == 2 * (len(sub.TIME_WINDOWS) - 1)
    # raw_rows used to read keys download_window() never wrote, so it was always 0.
    assert summary["raw_rows"] == summary["master_rows"]


def test_fetch_failure_is_an_error_and_keeps_earlier_output(tmp_path, offline, monkeypatch):
    raw_dir = tmp_path / "data" / "staging" / "raw" / "subawards"
    raw_dir.mkdir(parents=True)
    kept = raw_dir / "subawards_grants_2018f2022.csv"
    kept.write_text("award_id\nOLD-1\n", encoding="utf-8")
    before = kept.read_bytes()
    failing = sub.TIME_WINDOWS[2]["start_date"]

    def respond(key, page):
        start, group = key
        if start == failing and group == "grants":
            return None
        return _page(_rows_for(start, group))

    _install(monkeypatch, respond)
    summary = sub._run(root=tmp_path, force=True)

    assert summary["errors"] == [
        "subawards_grants_2018f2022.csv: fetch failed (request failed on page 1)"
    ]
    assert kept.read_bytes() == before
    # The other slices still downloaded.
    assert summary["raw_rows"] == 2 * len(sub.TIME_WINDOWS) - 1


def test_failure_after_first_page_is_not_silent_truncation(tmp_path, offline, monkeypatch):
    def respond(key, page):
        start, group = key
        if start == EARLY and group == "grants":
            return _page([_row("P1")], has_next=True) if page == 1 else None
        return _page(_rows_for(start, group))

    _install(monkeypatch, respond)
    summary = sub._run(root=tmp_path, force=True)

    assert summary["errors"] == [
        "subawards_grants_2000f2009.csv: fetch failed (request failed on page 2)"
    ]
    assert summary["warnings"] == []


@pytest.mark.parametrize(
    ("summary", "argv", "expected"),
    [
        # Valid master, empty early slices only: success.
        ({"status": "OK", "master_rows": 6, "errors": [], "warnings": ["x: no results"]}, [], 0),
        # Valid master, but a real fetch failure: failure.
        ({"status": "OK", "master_rows": 6, "errors": ["x: fetch failed"], "warnings": []}, [], 1),
        # Every slice empty: still a failure unless explicitly allowed.
        ({"status": "EMPTY", "master_rows": 0, "errors": [], "warnings": ["x"]}, [], 1),
        (
            {"status": "EMPTY", "master_rows": 0, "errors": [], "warnings": ["x"]},
            ["--allow-empty-success"],
            0,
        ),
    ],
)
def test_main_exit_code(monkeypatch, summary, argv, expected):
    full = {"raw_rows": 0, "master_path": "m.csv", **summary}
    monkeypatch.setattr(sub, "_run", lambda **kwargs: full)
    monkeypatch.setattr(sys, "argv", ["download_subawards.py", *argv])
    assert sub.main() == expected
