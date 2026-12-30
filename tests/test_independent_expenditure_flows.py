"""Schedule E: a money flow to the vendor paid, plus a non-money stance link to the candidate."""

import pandas as pd
import pytest

from moneysweep.entity_network.money_flow_rows import EXACT, NEGATIVE
from moneysweep.political_finance import independent_expenditures as ie
from moneysweep.political_finance.flow_graph import build_political_finance_graph
from moneysweep.political_finance.money_flows import money_flow_observations
from scripts import build_campaign_finance_entities as mod
from scripts.build_relationship_vocabulary_crosswalk import (
    CODE_VOCABULARY,
    extract,
    load_crosswalk,
)
from tests.test_campaign_finance_money_flows import _receipt, _write_inputs


def _line(indicator="S", payee="ACME MEDIA LLC", amount="75", **extra):
    row = {
        "cycle": "2024",
        "committee_id": "C1",
        "committee_name": "FRIENDS OF X",
        "candidate_id": "H1",
        "candidate_name": "CANDIDATE X",
        "support_oppose_indicator": indicator,
        "expenditure_amount": amount,
        "expenditure_date": "2024-03-01",
        "payee_name": payee,
        "payee_state": "PR",
        "memo_code": "",
        "is_notice": "False",
    }
    row.update(extra)
    return row


@pytest.mark.parametrize(
    "indicator,expected",
    [("S", ie.SUPPORT), ("o", ie.OPPOSE), ("", ie.UNKNOWN), ("X", ie.UNKNOWN), (None, ie.UNKNOWN)],
)
def test_stance_never_assumes_support(indicator, expected):
    assert ie.stance(indicator) == expected


@pytest.mark.parametrize(
    "row,expected",
    [
        ({"memo_code": "X"}, True),
        ({"is_notice": "True"}, True),
        ({"is_notice": "False", "memo_code": ""}, False),
        ({}, False),
    ],
)
def test_memo_lines_and_notices_are_flagged(row, expected):
    assert ie.memo_or_notice(row) is expected


def _cf_edges(tmp_path, lines):
    processed = tmp_path / "data" / "staging" / "processed"
    _write_inputs(processed, [_receipt("100")], lines)
    result = mod.run(root=tmp_path)
    edges = pd.read_csv(processed / "pr_campaign_finance_edges.csv", dtype=str).fillna("")
    return result, edges[edges["source_dataset"] == "fec_schedule_e"]


def test_campaign_finance_line_with_payee_is_a_vendor_flow_and_a_stance_link(tmp_path):
    _, rows = _cf_edges(tmp_path, [_line("O")])
    link = rows[rows["edge_type"] == "ADVOCATES_FOR"]
    flow = rows[rows["flow_type"] != ""]
    assert len(link) == len(flow) == 1
    link, flow = link.iloc[0], flow.iloc[0]
    assert (link["target_entity_type"], link["amount"], link["stance"]) == (
        "candidate",
        "",
        "OPPOSE",
    )
    assert link["payee_missing"] == "false"
    assert flow["edge_type"] == ""
    assert (flow["flow_type"], flow["transaction_type"]) == (ie.FLOW_TYPE, ie.TRANSACTION_TYPE)
    assert flow["source_entity_id"] == "C1"
    assert flow["target_entity_type"] == "vendor"
    assert flow["target_entity_id"] != link["target_entity_id"]  # the candidate is not paid
    assert flow["candidate_entity_id"] == link["target_entity_id"]
    assert (flow["amount"], flow["flow_amount_state"], flow["stance"]) == ("75", EXACT, "OPPOSE")


def test_campaign_finance_line_without_payee_is_a_flagged_stance_link_only(tmp_path):
    result, rows = _cf_edges(tmp_path, [_line(payee="", amount="75")])
    assert len(rows) == 1
    link = rows.iloc[0]
    assert link["edge_type"] == "ADVOCATES_FOR"
    assert (link["payee_missing"], link["unattributed_amount_text"]) == ("true", "75")
    assert link["amount"] == "" and link["flow_type"] == ""
    assert result["ie_payee_missing"] == 1


def test_campaign_finance_csv_from_before_payee_capture_still_builds(tmp_path):
    old = {k: v for k, v in _line().items() if k not in {"payee_name", "payee_state"}}
    _, rows = _cf_edges(tmp_path, [old])
    assert list(rows["edge_type"]) == ["ADVOCATES_FOR"]
    assert list(rows["payee_missing"]) == ["true"]


def test_campaign_finance_negative_amount_is_flagged_not_reversed(tmp_path):
    _, rows = _cf_edges(tmp_path, [_line(amount="-20")])
    flow = rows[rows["flow_type"] != ""].iloc[0]
    assert (flow["amount"], flow["flow_amount_state"]) == ("-20", NEGATIVE)


def _graph(lines):
    return build_political_finance_graph(independent_expenditures=pd.DataFrame(lines))


def test_flow_graph_splits_the_same_way():
    lines = [
        _line("S", transaction_id="E1"),
        _line("", payee="", transaction_id="E2"),
        _line("O", memo_code="X", transaction_id="E3"),
    ]
    edges = _graph(lines)["edges"].fillna("")
    links = edges[edges["edge_type"] == "ADVOCATES_FOR"]
    flows = edges[edges["flow_type"] != ""]
    assert len(links) == 3 and len(flows) == 2
    assert set(links["target_entity_id"]) == {"fec_candidate:H1"}
    assert dict(zip(links["source_record_id"], links["stance"])) == {
        "E1": "SUPPORT",
        "E2": "UNKNOWN",
        "E3": "OPPOSE",
    }
    assert (links["amount"] == "").all()
    missing = links[links["source_record_id"] == "E2"].iloc[0]
    assert (missing["payee_missing"], missing["unattributed_amount_text"]) == ("true", "75")
    assert set(flows["transaction_type"]) == {ie.TRANSACTION_TYPE}
    assert set(flows["candidate_entity_id"]) == {"fec_candidate:H1"}
    assert not flows["target_entity_id"].str.startswith("fec_candidate:").any()
    assert dict(zip(flows["source_record_id"], flows["memo_or_notice"])) == {
        "E1": "false",
        "E3": "true",
    }
    observations = money_flow_observations(edges)
    assert {o.flow_type for o in observations} == {ie.FLOW_TYPE}
    assert {o.amount for o in observations} == {"75"}


def test_both_emitters_agree_on_counts(tmp_path):
    lines = [_line("S"), _line("O", payee=""), _line("", payee="OTHER VENDOR")]
    _, cf_rows = _cf_edges(tmp_path, lines)
    graph_lines = [dict(line, transaction_id=f"E{i}") for i, line in enumerate(lines)]
    fg = _graph(graph_lines)["edges"].fillna("")
    for frame in (cf_rows, fg):
        assert (frame["edge_type"] == "ADVOCATES_FOR").sum() == 3
        assert (frame["flow_type"] == ie.FLOW_TYPE).sum() == 2


def test_no_independent_expenditure_term_is_written_as_an_edge():
    crosswalk = load_crosswalk()
    concepts = {
        term: mapping.get("concept")
        for term, mapping in crosswalk["mappings"].get(CODE_VOCABULARY, {}).items()
    }
    assert ie.FLOW_TYPE not in concepts.values()
    code_terms = extract()["vocabularies"][CODE_VOCABULARY]
    assert "ADVOCATES_FOR" in code_terms
    assert not {"SUPPORTED", "OPPOSED"} & set(code_terms)
    assert not any(term.startswith("INDEPENDENT_EXPENDITURE") for term in code_terms)
