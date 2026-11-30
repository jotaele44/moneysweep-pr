"""V1 real-data validation: measurement logic on a committed fixture of real USAspending rows.

The fixture under tests/fixtures/financial_intelligence_ms03/ holds 21 rows taken
from the FY2025 snapshot measured in reports/financial_intelligence_ms03_validation_v1.
They were chosen for the edge cases that snapshot exposed.
"""

import json
import shutil
from pathlib import Path

import pytest

from scripts.validate_financial_intelligence_ms03 import (
    OUT_JSON,
    OUT_MD,
    _payload,
    compare,
    jurisdiction,
    load_snapshot,
    main,
    measure_snapshot,
    render_markdown,
)

FIXTURE = Path(__file__).parent / "fixtures" / "financial_intelligence_ms03"


@pytest.fixture(scope="module")
def measured():
    manifest, groups = load_snapshot(FIXTURE)
    return measure_snapshot(manifest, groups)


def test_every_real_row_is_accepted(measured):
    for source in measured["sources"].values():
        assert source["accepted"] == source["rows"]
        assert source["rejected_by_reason"] == {}


def test_award_id_is_not_an_identity(measured):
    prime = measured["sources"]["prime"]
    assert prime["award_id_collisions"] == 1
    assert prime["rows_sharing_an_award_id"] == 2
    assert prime["repeated_record_ids"] == 0


def test_subaward_identity_narrows_but_does_not_remove_ambiguity(measured):
    grant = measured["sources"]["sub_grant"]
    # Subaward numbers alone: two numbers shared by six rows.
    assert grant["repeated_subaward_numbers"] == 2
    assert grant["rows_sharing_a_subaward_number"] == 6
    # Prime award + subaward number + subrecipient UEI: two identities still repeat.
    assert grant["repeated_record_ids"] == 2
    assert grant["rows_with_repeated_record_id"] == 4
    assert grant["conflicting_manifestations"] == 1
    assert grant["identical_raw_rows"] == 1


def test_an_exact_duplicate_row_is_refused_not_collapsed():
    _, groups = load_snapshot(FIXTURE)
    raw = [json.dumps(r, sort_keys=True) for r in groups["sub_grant"]]
    duplicate = json.loads(next(r for r in raw if raw.count(r) > 1))
    manifest, _ = load_snapshot(FIXTURE)
    only_duplicates = {"prime": [], "sub_contract": [], "sub_grant": [duplicate, duplicate]}
    files = {k: dict(v) for k, v in manifest["files"].items()}
    result = measure_snapshot({**manifest, "files": files}, only_duplicates)
    assert result["rollups"]["all_sources"]["outcome"] == "FAIL_CLOSED"
    assert "repeated" in result["rollups"]["all_sources"]["reason"]


def test_rollups_fail_closed_for_the_right_reason(measured):
    rollups = measured["rollups"]
    assert rollups["all_sources"]["outcome"] == "FAIL_CLOSED"
    assert "conflicting manifestations" in rollups["all_sources"]["reason"]
    assert rollups["prime_and_contract_subawards"]["outcome"] == "FAIL_CLOSED"
    assert "cannot be summed" in rollups["prime_and_contract_subawards"]["reason"]


def test_totals_and_double_count_exposure(measured):
    totals = measured["totals"]
    assert totals["prime_contracts"]["amount_decimal"] == "2062825837.26"
    assert totals["contract_subawards"]["amount_decimal"] == "2674561.89"
    nested = totals["contract_subawards_inside_fetched_primes"]
    assert nested == {"rows": 2, "amount_decimal": "2147918.37"}


def test_direction_and_domain_split(measured):
    prime = measured["sources"]["prime"]
    assert prime["direction"] == {"INBOUND": 4, "PERFORMED_IN_PR": 6}
    assert prime["performed_in_pr_amount"] == "1618588219.51"
    assert measured["domain_split"] == {"MS03": 13, "MS14": 8}


def test_subaward_place_of_performance_is_read_from_the_populated_field(measured):
    assert measured["sources"]["sub_contract"]["missing_sub_place_of_performance"] == 0
    assert measured["sources"]["sub_grant"]["missing_sub_place_of_performance"] == 0


@pytest.mark.parametrize(
    "location,expected",
    [
        ({"location_country_code": "USA", "state_code": "PR"}, "PR"),
        ({"location_country_code": "USA", "state_code": "PA"}, "US"),
        ({"location_country_code": "USA", "state_code": None}, None),
        ({"location_country_code": "ESP", "state_code": None}, "ESP"),
        (None, None),
        ("PR", None),
    ],
)
def test_jurisdiction(location, expected):
    assert jurisdiction(location) == expected


def test_tampered_snapshot_is_refused(tmp_path):
    copy = tmp_path / "snap"
    shutil.copytree(FIXTURE, copy)
    path = copy / "prime_contracts.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace("0.0", "1.0", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256"):
        load_snapshot(copy)


def test_compare_reports_content_drift():
    _, first = load_snapshot(FIXTURE)
    second = json.loads(json.dumps(first))
    second["prime"][0]["Award Amount"] = "123.45"
    second["prime"].pop()
    result = compare(first, second)["prime"]
    assert result["amount_changed"] == 1
    assert result["only_in_first"] == 1
    assert result["in_both"] == len(first["prime"]) - 1


def test_subaward_request_uses_one_award_type_group():
    body = _payload(2025, ["02", "03", "04", "05"], ["Sub-Award ID"], 1, sub=True)
    assert body["spending_level"] == "subawards"
    assert "subawards" not in body["filters"]
    assert body["sort"] == "Sub-Award Amount"
    assert body["filters"]["time_period"] == [
        {"start_date": "2024-10-01", "end_date": "2025-09-30"}
    ]


def test_committed_report_is_consistent():
    assert OUT_JSON.exists() and OUT_MD.exists()
    report = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    assert report["certification"] == "WITHHELD"
    assert OUT_MD.read_text(encoding="utf-8") == render_markdown(report)
    assert main(["check"]) == 0
