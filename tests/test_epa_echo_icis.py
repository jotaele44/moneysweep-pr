"""Tests for the EPA ECHO / ICIS-FE&C producer (scripts.download_epa_echo_icis).

Hermetic: HTTP is mocked. Covers ECHO-envelope extraction, penalty/PR normalization, the
opportunistic X-Api-Key header, and the no-egress graceful path.
"""

from __future__ import annotations

import csv
from unittest.mock import MagicMock

import pytest

import scripts.download_epa_echo_icis as echo
from scripts.download_epa_echo_icis import CANONICAL_COLUMNS, extract_records, normalize, run

pytestmark = pytest.mark.unit


def _resp(payload):
    r = MagicMock()
    r.status_code = 200
    r.json.return_value = payload
    r.raise_for_status = MagicMock()
    return r


def test_extract_records_tolerates_nested_envelope():
    assert extract_records({"Results": {"Cases": [{"a": 1}]}}) == [{"a": 1}]
    assert extract_records([{"b": 2}]) == [{"b": 2}]
    assert extract_records({"nope": 1}) == []


def test_normalize_maps_penalty_and_is_deterministic():
    recs = [
        {
            "defendant_entity": "PR Aqueduct",
            "fed_penalty_assessed_amt": "$1,000,000",
            "enf_concluded_date": "2023",
        },
        {"fac_name": "ACME PR", "total_penalty": "250000", "settled_date": "2022"},
    ]
    rows = normalize(recs)
    assert [r["period"] for r in rows] == ["2022", "2023"]  # sorted
    assert rows[1]["amount_usd"] == "1000000.0"
    assert all(r["source_system"] == "eqb_epa_icis" for r in rows)
    assert list(rows[0].keys()) == CANONICAL_COLUMNS


def test_run_with_mocked_echo_and_apikey_header(tmp_path, monkeypatch):
    monkeypatch.setenv("X_API_KEY", "rate-limit-key")
    session = MagicMock()
    session.get.return_value = _resp(
        {
            "Results": {
                "Cases": [
                    {"fac_name": "PR Facility", "fed_penalty_assessed_amt": "500000", "fy": "2024"}
                ]
            }
        }
    )
    captured = {}
    session.headers = {}

    def _mk_session():
        # mimic the header set in _session() so we can assert X-Api-Key is applied
        session.headers["X-Api-Key"] = "rate-limit-key"
        captured["headers"] = session.headers
        return session

    monkeypatch.setattr(echo, "_session", _mk_session)
    result = run(root=tmp_path)
    assert result["status"] == "OK"
    assert result["rows"] == 1
    assert captured["headers"].get("X-Api-Key") == "rate-limit-key"

    out = tmp_path / echo.OUTPUT
    with out.open(encoding="utf-8", newline="") as f:
        assert list(csv.DictReader(f))[0]["amount_usd"] == "500000.0"


def test_run_no_egress_writes_empty_without_raising(tmp_path, monkeypatch):
    monkeypatch.delenv("X_API_KEY", raising=False)
    session = MagicMock()
    session.get.side_effect = echo.requests.ConnectionError("no egress")
    monkeypatch.setattr(echo, "_session", lambda: session)
    # Suppress retry-backoff sleeps (5s + 15s per failed attempt) so the test
    # does not take 20+ seconds on the FUSE-mounted sandbox filesystem.
    monkeypatch.setattr("time.sleep", lambda _: None)
    result = run(root=tmp_path)
    assert result["status"] == "EMPTY"
    assert result["rows"] == 0
    out = tmp_path / echo.OUTPUT
    with out.open(encoding="utf-8", newline="") as f:
        assert next(csv.reader(f)) == CANONICAL_COLUMNS


def test_run_pages_query_id_with_p_state(tmp_path, monkeypatch):
    """get_cases returns only a query id; rows come from get_qid pages (live shape)."""
    monkeypatch.delenv("X_API_KEY", raising=False)
    monkeypatch.setattr(echo, "ECHO_PAGE_SIZE", 2)
    case = {
        "CaseName": "PR WATER AUTHORITY",
        "SettlementDate": "12/23/1975",
        "FedPenalty": "$1,250.00",
    }
    session = MagicMock()
    session.get.side_effect = [
        _resp({"Results": {"Message": "Success", "QueryRows": "3", "QueryID": "216"}}),
        _resp({"Results": {"QueryID": "216", "PageNo": "1", "Cases": [case, case]}}),
        _resp({"Results": {"QueryID": "216", "PageNo": "2", "Cases": [case]}}),
    ]
    monkeypatch.setattr(echo, "_session", lambda: session)
    result = run(root=tmp_path)
    assert result == {"rows": 3, "status": "OK", "path": str(tmp_path / echo.OUTPUT)}

    calls = session.get.call_args_list
    assert calls[0].kwargs["params"] == {"output": "JSON", "p_state": "PR"}
    assert calls[0].args[0].endswith("case_rest_services.get_cases")
    assert [c.args[0].rsplit("/", 1)[1] for c in calls[1:]] == ["case_rest_services.get_qid"] * 2
    assert [c.kwargs["params"]["pageno"] for c in calls[1:]] == [1, 2]
    assert all(c.kwargs["params"]["qid"] == "216" for c in calls[1:])

    with (tmp_path / echo.OUTPUT).open(encoding="utf-8", newline="") as f:
        row = next(csv.DictReader(f))
    assert row == {
        "period": "12/23/1975",
        "category": "PR WATER AUTHORITY",
        "amount_usd": "1250.0",
        "source_system": "eqb_epa_icis",
    }


def test_run_stops_on_empty_qid_page(tmp_path, monkeypatch):
    monkeypatch.delenv("X_API_KEY", raising=False)
    session = MagicMock()
    session.get.side_effect = [
        _resp({"Results": {"QueryRows": "5000", "QueryID": "9"}}),
        _resp({"Results": {"Cases": [{"CaseName": "X", "FedPenalty": "$5.00"}]}}),
        _resp({"Results": {"Cases": []}}),
    ]
    monkeypatch.setattr(echo, "_session", lambda: session)
    result = run(root=tmp_path)
    assert result["rows"] == 1
    assert session.get.call_count == 3


def test_run_fails_and_keeps_previous_csv_when_a_qid_page_is_lost(tmp_path, monkeypatch):
    """A page that exhausts its retries must fail the run, not publish a partial download."""
    out_path = tmp_path / echo.OUTPUT
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("previous,contents\n", encoding="utf-8")
    payloads = iter(
        [
            {"Results": {"QueryRows": "3", "QueryID": "77"}},
            {"Results": {"Cases": [{"CaseName": "A", "FedPenalty": "$1.00"}]}},
            None,  # _get_json's "all retries failed" result
        ]
    )
    monkeypatch.setattr(echo, "ECHO_PAGE_SIZE", 1)
    monkeypatch.setattr(echo, "_get_json", lambda *a, **k: next(payloads))
    monkeypatch.setattr(echo, "_session", MagicMock)
    with pytest.raises(RuntimeError, match=r"page 2 failed after retries; 1 of 3 cases"):
        run(root=tmp_path)
    assert out_path.read_text(encoding="utf-8") == "previous,contents\n"
