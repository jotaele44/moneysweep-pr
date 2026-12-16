"""Political-finance money rows are MoneyFlowObservation records, not relationship edges."""

import hashlib

import pandas as pd
import pytest

from moneysweep.entity_network import MoneyFlowObservation
from moneysweep.political_finance.completion import build_transfer_edges
from moneysweep.political_finance.flow_graph import (
    EDGE_COLUMNS,
    build_political_finance_graph,
    find_flow_paths,
    normalize_name,
)
from moneysweep.political_finance.money_flows import (
    EXACT,
    NEGATIVE,
    UNKNOWN,
    UNPARSEABLE,
    amount_state,
    flow_row,
    money_flow_observations,
)


def _graph():
    contributions = pd.DataFrame(
        [
            {
                "contributor_name": "Donor A",
                "committee_id": "C1",
                "committee_name": "Committee",
                "amount": "100.50",
                "date": "2026-01-02",
                "transaction_id": "R1",
            },
            {
                "contributor_name": "Donor B",
                "committee_id": "C1",
                "committee_name": "Committee",
                "amount": "-25",
                "transaction_id": "R2",
            },
        ]
    )
    disbursements = pd.DataFrame(
        [
            {
                "committee_id": "C1",
                "committee_name": "Committee",
                "recipient_name": "Vendor A",
                "disbursement_amount": "80",
                "transaction_id": "D1",
            }
        ]
    )
    independent_expenditures = pd.DataFrame(
        [
            {
                "committee_id": "C9",
                "candidate_id": "P1",
                "support_oppose_indicator": "O",
                "expenditure_amount": "10",
                "transaction_id": "E1",
            }
        ]
    )
    return build_political_finance_graph(
        contributions=contributions,
        disbursements=disbursements,
        independent_expenditures=independent_expenditures,
    )


@pytest.mark.parametrize(
    "value,expected",
    [
        ("100.50", ("100.50", EXACT)),
        (" 7 ", ("7", EXACT)),
        (12, ("12", EXACT)),
        ("", (None, UNKNOWN)),
        (None, (None, UNKNOWN)),
        (float("nan"), (None, UNKNOWN)),
        ("-25", (None, NEGATIVE)),
        ("1,000", (None, UNPARSEABLE)),
        ("abc", (None, UNPARSEABLE)),
        ("NaN", (None, UNPARSEABLE)),
        (2500.0, (None, UNPARSEABLE)),  # a binary float is not an exact amount
    ],
)
def test_amount_state(value, expected):
    assert amount_state(value) == expected


def test_receipts_and_disbursements_are_money_flows():
    edges = _graph()["edges"].fillna("")
    assert list(edges.columns) == EDGE_COLUMNS
    flows = edges[edges["flow_type"] != ""]
    assert set(flows["transaction_type"]) == {"DONATED_TO", "DISBURSED_TO"}
    assert (flows["edge_type"] == "").all()
    by_type = dict(zip(flows["transaction_type"], flows["flow_type"]))
    assert by_type == {"DONATED_TO": "MONEY_CONTRIBUTION", "DISBURSED_TO": "MONEY_PAYMENT"}


def test_independent_expenditures_stay_edges():
    # The target is the candidate the money is spent against, not a payee.
    edges = _graph()["edges"].fillna("")
    ie = edges[edges["edge_type"] == "INDEPENDENT_EXPENDITURE_AGAINST"]
    assert len(ie) == 1
    assert ie.iloc[0]["flow_type"] == ""
    assert ie.iloc[0]["target_entity_id"] == "fec_candidate:P1"


def test_source_amount_text_is_kept_and_negative_is_flagged_not_reversed():
    edges = _graph()["edges"].fillna("")
    negative = edges[edges["source_record_id"] == "R2"].iloc[0]
    assert negative["amount"] == "-25"
    assert negative["flow_amount_state"] == NEGATIVE
    assert negative["target_entity_id"] == "fec_committee:C1"  # direction unchanged


def test_persisted_rows_read_back_as_observations():
    observations = {o.flow_id: o for o in money_flow_observations(_graph()["edges"])}
    assert len(observations) == 3
    assert all(isinstance(o, MoneyFlowObservation) for o in observations.values())
    by_record = {o.source_manifestation_id: o for o in observations.values()}
    exact = by_record["fec_schedule_a:R1"]
    assert (exact.amount, exact.currency, exact.observed_date) == ("100.50", "USD", "2026-01-02")
    assert exact.flow_type == "MONEY_CONTRIBUTION"
    negative = by_record["fec_schedule_a:R2"]
    assert (negative.amount, negative.currency) == (None, None)


def test_csv_round_trip_keeps_observations(tmp_path):
    edges = _graph()["edges"]
    path = tmp_path / "political_transactions.csv"
    edges.to_csv(path, index=False)
    reread = pd.read_csv(path, dtype=str, keep_default_na=False)
    assert money_flow_observations(reread) == money_flow_observations(edges)


def test_ids_are_unchanged_from_the_edge_formula():
    edges = _graph()["edges"].fillna("")
    row = edges[edges["transaction_type"] == "DONATED_TO"].iloc[0]
    parts = (
        "fec_schedule_a",
        row["source_record_id"],
        row["source_entity_id"],
        row["target_entity_id"],
        "DONATED_TO",
    )
    raw = "|".join(normalize_name(p) for p in parts)
    assert row["edge_id"] == f"pfe_{hashlib.sha256(raw.encode('utf-8')).hexdigest()[:20]}"


def test_transfer_id_is_unchanged_from_the_edge_formula():
    disbursements = pd.DataFrame(
        [{"committee_id": "C1", "recipient_committee_id": "C2", "transaction_id": "T1"}]
    )
    row = build_transfer_edges(disbursements, ["C2"]).iloc[0]
    parts = ("fec_schedule_b", "T1", "fec_committee:C1", "fec_committee:C2", "TRANSFERRED_TO")
    raw = "|".join(str(p).strip().upper() for p in parts)
    assert row["edge_id"] == f"pfe_{hashlib.sha256(raw.encode()).hexdigest()[:20]}"
    assert row["flow_amount_state"] == UNKNOWN


def test_flow_paths_still_traverse_money_rows():
    graph = _graph()
    donor = graph["entities"].loc[graph["entities"]["canonical_name"] == "Donor A", "entity_id"]
    paths = find_flow_paths(graph["edges"], donor.iloc[0], max_hops=4)
    assert paths["hop_count"].max() == 2


def test_only_known_money_subtypes_become_flows():
    with pytest.raises(ValueError, match="not a political-finance money flow"):
        flow_row(
            flow_id="x",
            payer_entity_id="a",
            payee_entity_id="b",
            transaction_type="AFFILIATED_WITH",
            row={},
            source="s",
            record_id="r",
        )
