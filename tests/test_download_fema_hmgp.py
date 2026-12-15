"""FEMA HMGP producer: live OpenFEMA dataset versions, filters and field names.

HMGP Disaster Summaries v2 returns 404 (the dataset is v3 now), and none of the
filters the producer tried exist on either dataset, so ``fema_hmgp`` came back
empty in the 2026-12 monthly source update. Network is mocked here.
"""

from __future__ import annotations

import logging

from scripts import download_fema as fema

LOG = logging.getLogger("test")

HMA_ROW = {
    "subapplicationIdentifier": "DR-4017-0037-R",
    "subapplicantName": "OFFICE OF THE GOVERNOR",
    "subapplicantStateAbbreviation": "PR",
    "subapplicationTitle": None,
    "primaryActivity": "Retrofit",
    "primarySubactivity": "Wind structural",
    "federalShareAmount": 274201.5,
    "totalObligatedAmount": 274202,
    "dateSubmittedToFema": "2012-10-23T00:00:00.000Z",
    "benefitingCounties": "San Juan",
    "disasterNumber": "4017",
}

SUMMARY_ROW = {
    "disasterNumber": 4671,
    "programName": "Hazard Mitigation Grant Program",
    "declarationTitle": "HURRICANE FIONA",
    "declarationDate": "2022-09-21T00:00:00.000Z",
    "disasterState": "Puerto Rico",
    "totalProjectFundsObligation": 6485455.57,
}


def test_endpoints_and_filters_match_live_datasets():
    assert fema.HMGP_ENDPOINT == (
        "https://www.fema.gov/api/open/v3/HazardMitigationGrantProgramDisasterSummaries"
    )
    assert fema.HMA_ENDPOINT == "https://www.fema.gov/api/open/v2/HmaSubapplications"
    assert fema.HMGP_PR_FILTER == "disasterState eq 'Puerto Rico'"
    assert fema.HMA_PR_FILTER == "subapplicantStateAbbreviation eq 'PR'"


def test_fetch_prefers_project_level_subapplications(monkeypatch):
    calls = []

    def _fake(endpoint, data_key, params, logger, simple_params=None):
        calls.append((endpoint, data_key, params))
        return [HMA_ROW] if data_key == fema.HMA_DATA_KEY else [SUMMARY_ROW]

    monkeypatch.setattr(fema, "_paginate", _fake)
    records, label = fema._fetch_hmgp_records(LOG)
    assert label == "hma_subapplications"
    assert records == [HMA_ROW]
    assert calls == [
        (fema.HMA_ENDPOINT, fema.HMA_DATA_KEY, {"$filter": fema.HMA_PR_FILTER}),
    ]


def test_fetch_falls_back_to_v3_summaries(monkeypatch):
    calls = []

    def _fake(endpoint, data_key, params, logger, simple_params=None):
        calls.append(data_key)
        return [] if data_key == fema.HMA_DATA_KEY else [SUMMARY_ROW]

    monkeypatch.setattr(fema, "_paginate", _fake)
    records, label = fema._fetch_hmgp_records(LOG)
    assert label == "hmgp_summaries"
    assert records == [SUMMARY_ROW]
    assert calls == [fema.HMA_DATA_KEY, fema.HMGP_DATA_KEY]


def test_fetch_reports_none_when_both_empty(monkeypatch):
    monkeypatch.setattr(fema, "_paginate", lambda *a, **k: [])
    assert fema._fetch_hmgp_records(LOG) == ([], "none")


def test_normalize_subapplication_fields():
    df = fema._normalize_hmgp([HMA_ROW], "hma_subapplications", "raw.csv")
    row = df.iloc[0].to_dict()
    assert row["award_id"] == "FEMA-HMGP-HMA-4017-DR-4017-0037-R"
    assert row["recipient_name"] == "OFFICE OF THE GOVERNOR"
    assert row["obligated_amount"] == 274202
    assert row["award_date"] == "2012-10-23"
    assert row["pop_state"] == "PR"
    assert row["pop_county"] == "San Juan"
    assert row["description"] == "Retrofit / Wind structural"
    assert row["source_dataset"] == "fema_hmgp"


def test_normalize_v3_summary_fields():
    df = fema._normalize_hmgp([SUMMARY_ROW], "hmgp_summaries", "raw.csv")
    row = df.iloc[0].to_dict()
    assert row["award_id"] == "FEMA-HMGP-4671"
    assert row["recipient_name"] == "Hazard Mitigation Grant Program"
    assert row["obligated_amount"] == 6485455.57
    assert row["award_date"] == "2022-09-21"
    assert row["pop_state"] == "PR"
    assert row["description"] == "HURRICANE FIONA"


def test_normalize_keeps_an_explicit_zero_obligation():
    """A reported obligation of 0 must not fall through to the federal share."""
    zero = {**HMA_ROW, "totalObligatedAmount": 0, "federalShareAmount": 28635.75}
    df = fema._normalize_hmgp([zero], "hma_subapplications", "raw.csv")
    assert df.iloc[0]["obligated_amount"] == 0


def test_normalize_falls_back_when_obligation_is_absent():
    missing = {**HMA_ROW, "totalObligatedAmount": None, "federalShareAmount": 28635.75}
    df = fema._normalize_hmgp([missing], "hma_subapplications", "raw.csv")
    assert df.iloc[0]["obligated_amount"] == 28635.75


def test_normalize_summary_keeps_an_explicit_zero_obligation():
    zero = {**SUMMARY_ROW, "totalProjectFundsObligation": 0, "projectAmount": 1000}
    df = fema._normalize_hmgp([zero], "hmgp_summaries", "raw.csv")
    assert df.iloc[0]["obligated_amount"] == 0
