"""Schedule A receipts are written as money flows; Schedule E stays a relationship edge."""

import pandas as pd
import pytest

from moneysweep.entity_network.money_flow_rows import (
    EXACT,
    NEGATIVE,
    UNKNOWN,
    UNPARSEABLE,
    amount_state,
    build_observation,
)
from scripts import build_campaign_finance_entities as mod
from scripts.campaign_finance_common import stable_id


def _write_inputs(processed, receipts, expenditures=()):
    processed.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(receipts).to_csv(processed / "pr_fec_contributions.csv", index=False)
    pd.DataFrame(
        [{"committee_id": "C1", "name": "FRIENDS OF X", "committee_type": "H", "state": "PR"}]
    ).to_csv(processed / "pr_fec_committees.csv", index=False)
    pd.DataFrame(
        columns=["committee_id", "recipient_name", "disbursement_amount", "disbursement_date"]
    ).to_csv(processed / "pr_fec_disbursements.csv", index=False)
    frame = (
        pd.DataFrame(list(expenditures))
        if expenditures
        else pd.DataFrame(columns=["committee_id", "candidate_id", "expenditure_amount"])
    )
    frame.to_csv(processed / "pr_fec_independent_expenditures.csv", index=False)


def _receipt(amount, name="DONOR X"):
    return {
        "cycle": "2024",
        "contributor_name": name,
        "contribution_receipt_amount": amount,
        "contribution_receipt_date": "2024-01-01",
        "committee_id": "C1",
        "committee_name": "FRIENDS OF X",
        "candidate_id": "H1",
        "candidate_name": "CANDIDATE X",
        "is_individual": "True",
    }


@pytest.mark.parametrize(
    "value,expected",
    [
        ("100", ("100", EXACT)),
        ("12.50", ("12.50", EXACT)),
        ("", (None, UNKNOWN)),
        (None, (None, UNKNOWN)),
        (float("nan"), (None, UNKNOWN)),
        ("-25", (None, NEGATIVE)),
        ("1,000", (None, UNPARSEABLE)),
        (100.5, (None, UNPARSEABLE)),
    ],
)
def test_amount_state(value, expected):
    assert amount_state(value) == expected


def test_only_an_exact_amount_reaches_the_observation():
    common = dict(
        flow_id="f",
        payer_entity_id="a",
        payee_entity_id="b",
        flow_type="MONEY_CONTRIBUTION",
        source_manifestation_id="s:1",
        currency="USD",
    )
    assert build_observation(amount="5", **common).amount == "5"
    negative = build_observation(amount="-5", **common)
    assert negative.amount is None and negative.currency is None


def test_receipts_are_money_flows_with_unchanged_ids(tmp_path):
    processed = tmp_path / "data" / "staging" / "processed"
    _write_inputs(processed, [_receipt("100"), _receipt("-40", "DONOR Y"), _receipt("")])
    mod.run(root=tmp_path)
    edges = pd.read_csv(processed / "pr_campaign_finance_edges.csv", dtype=str).fillna("")
    assert len(edges) == 3
    assert set(edges["edge_type"]) == {""}
    assert set(edges["transaction_type"]) == {"CONTRIBUTED_TO"}
    assert set(edges["flow_type"]) == {"MONEY_CONTRIBUTION"}
    assert list(edges["flow_amount_state"]) == [EXACT, NEGATIVE, UNKNOWN]
    assert list(edges["amount"]) == ["100", "-40", ""]  # source text kept, nothing reversed
    assert edges.loc[0, "edge_id"] == stable_id("cfedge", "fec_a", 0, "DONOR X", "C1")


def test_independent_expenditures_stay_relationship_edges(tmp_path):
    processed = tmp_path / "data" / "staging" / "processed"
    expenditure = {
        "cycle": "2024",
        "committee_id": "C1",
        "candidate_id": "H1",
        "candidate_name": "CANDIDATE X",
        "support_oppose_indicator": "S",
        "expenditure_amount": "75",
        "expenditure_date": "2024-03-01",
    }
    _write_inputs(processed, [_receipt("100")], [expenditure])
    mod.run(root=tmp_path)
    edges = pd.read_csv(processed / "pr_campaign_finance_edges.csv", dtype=str).fillna("")
    ie = edges[edges["source_dataset"] == "fec_schedule_e"]
    assert len(ie) == 1
    assert ie.iloc[0]["edge_type"] == "SUPPORTED"
    assert ie.iloc[0]["flow_type"] == ""
