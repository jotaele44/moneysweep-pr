"""Tests for scripts/influence_graph_builder.py."""

import csv
import json
from pathlib import Path

import pytest

from scripts.influence_graph_builder import build_graph, _add_edge, _compute_metrics


@pytest.fixture
def graph_repo(tmp_path):
    proc = tmp_path / "data" / "staging" / "processed"
    proc.mkdir(parents=True)

    awards = [
        {
            "award_id": "AW001",
            "recipient_name": "Prime Corp",
            "recipient_uei": "PUEI001",
            "parent_uei": "PAR001",
            "obligated_amount": "5000000",
            "awarding_agency": "FEMA",
            "pop_county": "San Juan",
        },
        {
            "award_id": "AW002",
            "recipient_name": "Beta LLC",
            "recipient_uei": "PUEI002",
            "parent_uei": "",
            "obligated_amount": "2000000",
            "awarding_agency": "HUD",
            "pop_county": "Ponce",
        },
    ]
    _write_csv(proc / "pr_all_awards_master.csv", awards)

    exec_dir = proc / "execution"
    exec_dir.mkdir(parents=True)
    chains = [
        {
            "chain_id": "C001",
            "prime_name": "Prime Corp",
            "sub_name": "Sub LLC",
            "award_id": "AW001",
            "subaward_amount": "250000",
            "link_confidence": "0.8",
            "municipality": "San Juan",
            "asset_id": "",
        },
    ]
    _write_csv(exec_dir / "execution_chain_master.csv", chains)

    return tmp_path


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


@pytest.mark.unit
def test_build_graph_returns_summary_keys(graph_repo):
    result = build_graph(graph_repo)
    for key in (
        "node_count",
        "edge_count",
        "graphml_written",
        "gexf_written",
        "top_25_written",
        "outputs",
    ):
        assert key in result


@pytest.mark.unit
def test_build_graph_emits_output_files(graph_repo):
    build_graph(graph_repo)
    out = graph_repo / "data" / "staging" / "processed" / "graphs"
    assert (out / "entity_nodes.csv").exists()
    assert (out / "entity_edges.csv").exists()
    assert (out / "graph_metrics.csv").exists()
    assert (out / "top_25_control_entities.csv").exists()


@pytest.mark.unit
def test_build_graph_node_count(graph_repo):
    result = build_graph(graph_repo)
    # Nodes: FEMA, HUD (agencies), Prime Corp, Beta LLC (primes),
    # PAR001 (parent), Sub LLC (sub), San Juan, Ponce (municipalities)
    assert result["node_count"] >= 6


@pytest.mark.unit
def test_build_graph_edge_types(graph_repo):
    build_graph(graph_repo)
    out = graph_repo / "data" / "staging" / "processed" / "graphs"
    with (out / "entity_edges.csv").open(encoding="utf-8") as f:
        edges = list(csv.DictReader(f))
    types = {e["edge_type"] for e in edges}
    assert "awards_to" in types
    assert "subawards_to" in types


@pytest.mark.unit
def test_build_graph_parent_edge_emitted(graph_repo):
    build_graph(graph_repo)
    out = graph_repo / "data" / "staging" / "processed" / "graphs"
    with (out / "entity_edges.csv").open(encoding="utf-8") as f:
        edges = list(csv.DictReader(f))
    parent_edges = [e for e in edges if e["edge_type"] == "parent_of"]
    # AW001 has parent_uei=PAR001 → should produce a parent_of edge
    assert len(parent_edges) >= 1


@pytest.mark.unit
def test_build_graph_top25_has_25_or_fewer(graph_repo):
    build_graph(graph_repo)
    out = graph_repo / "data" / "staging" / "processed" / "graphs"
    with (out / "top_25_control_entities.csv").open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert 1 <= len(rows) <= 25


@pytest.mark.unit
def test_build_graph_summary_json_written(graph_repo):
    build_graph(graph_repo)
    summary_path = (
        graph_repo / "data" / "staging" / "processed" / "graphs" / "influence_graph_summary.json"
    )
    assert summary_path.exists()
    payload = json.loads(summary_path.read_text())
    assert "node_count" in payload
    assert "edge_count" in payload


@pytest.mark.unit
def test_add_edge_skips_empty_nodes():
    edges: list = []
    nodes: dict = {}
    _add_edge(edges, nodes, "", "target", "awards_to")
    _add_edge(edges, nodes, "source", "", "awards_to")
    assert len(edges) == 0
    assert len(nodes) == 0


@pytest.mark.unit
def test_add_edge_creates_node_entries():
    edges: list = []
    nodes: dict = {}
    _add_edge(
        edges,
        nodes,
        "Agency A",
        "Prime B",
        "awards_to",
        1000,
        "test.csv",
        "E1",
        0.9,
        "agency",
        "prime",
    )
    assert "Agency A" in nodes
    assert "Prime B" in nodes
    assert nodes["Agency A"]["node_type"] == "agency"
    assert nodes["Prime B"]["node_type"] == "prime"
    assert len(edges) == 1
    assert edges[0]["edge_type"] == "awards_to"


@pytest.fixture
def graph_repo_with_ngos(graph_repo):
    ngo_dir = graph_repo / "data" / "staging" / "processed" / "ngos"
    ngo_dir.mkdir(parents=True)
    _write_csv(
        ngo_dir / "ngo_funding_edges.csv",
        [
            {
                "edge_id": "NE1",
                "source_entity": "FEMA",
                "target_ngo_id": "ngo_aaa",
                "target_name": "Fundacion Comunitaria",
                "award_id": "AW001",
                "amount": "125000",
                "municipality": "San Juan",
                "confidence": "90",
            },
        ],
    )
    _write_csv(
        ngo_dir / "ngo_asset_edges.csv",
        [
            {
                "ngo_id": "ngo_aaa",
                "asset_id": "PW-100",
                "municipality": "San Juan",
                "relationship_type": "executes",
                "evidence_class": "award_id_match",
                "confidence": "80",
            },
        ],
    )
    _write_csv(
        ngo_dir / "ngo_fiscal_sponsor_edges.csv",
        [
            {
                "sponsor_ngo_id": "ngo_central",
                "sponsored_entity": "ngo_aaa",
                "relationship_type": "group_exemption",
                "source_file": "irs_eo_bmf:x.csv",
                "confidence": "70",
            },
        ],
    )
    return graph_repo


@pytest.mark.unit
def test_build_graph_merges_ngo_edges(graph_repo_with_ngos):
    build_graph(graph_repo_with_ngos)
    out = graph_repo_with_ngos / "data" / "staging" / "processed" / "graphs"
    with (out / "entity_edges.csv").open(encoding="utf-8") as f:
        edges = list(csv.DictReader(f))
    types = {e["edge_type"] for e in edges}
    assert "funds_ngo" not in types  # a money row, not a relationship edge
    assert "executes_project" in types
    assert "fiscal_sponsor_of" in types
    # NGO node carries its label, and the funder→NGO flow row rescales 90 → 0.9
    funds = [e for e in edges if e["transaction_type"] == "funds_ngo"]
    assert funds and all(e["flow_type"] == "MONEY_FUNDING" and e["edge_type"] == "" for e in funds)
    assert any(e["target"] == "ngo_aaa" and float(e["confidence"]) == 0.9 for e in funds)


@pytest.mark.unit
def test_build_graph_ngo_edges_absent_when_no_files(graph_repo):
    build_graph(graph_repo)
    out = graph_repo / "data" / "staging" / "processed" / "graphs"
    with (out / "entity_edges.csv").open(encoding="utf-8") as f:
        edges = list(csv.DictReader(f))
    types = {e["edge_type"] for e in edges} | {e["transaction_type"] for e in edges}
    assert "funds_ngo" not in types


@pytest.mark.unit
def test_compute_metrics_contract_value_weight():
    nodes = {"A": {"node_type": "agency"}, "B": {"node_type": "prime"}}
    edges = [
        {
            "source": "A",
            "target": "B",
            "edge_type": "awards_to",
            "weight": 5000000.0,
            "manual_review_required": False,
        },
    ]
    metrics = _compute_metrics(nodes, edges)
    by_node = {m["node"]: m for m in metrics}
    assert by_node["A"]["contract_value_weight"] == 5000000.0
    assert by_node["B"]["contract_value_weight"] == 5000000.0


@pytest.fixture
def graph_repo_with_money(graph_repo):
    proc = graph_repo / "data" / "staging" / "processed"
    _write_csv(
        proc / "pr_fec_contributions.csv",
        [
            {
                "contributor_name": "Donor A",
                "committee_name": "Cmte X",
                "transaction_id": "T1",
                "amount": "2500",
            },
            {
                "contributor_name": "Donor B",
                "committee_name": "Cmte X",
                "transaction_id": "T2",
                "amount": "$1,000",
            },
            {
                "contributor_name": "Donor C",
                "committee_name": "Cmte X",
                "transaction_id": "T3",
                "amount": "-50",
            },
            {
                "contributor_name": "Donor D",
                "committee_name": "Cmte X",
                "transaction_id": "T4",
                "amount": "",
            },
        ],
    )
    _write_csv(
        proc / "pr_emma_bonds.csv",
        [
            {
                "issuer": "PRIFA",
                "underwriter": "Bank U",
                "cusip": "C1",
                "amount": "1000000",
                "project_asset": "ASSET-1",
            },
        ],
    )
    return graph_repo


def _edges(repo: Path) -> list[dict]:
    out = repo / "data" / "staging" / "processed" / "graphs"
    with (out / "entity_edges.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


@pytest.mark.unit
def test_money_edges_are_flow_marked_with_weight_unchanged(graph_repo_with_money):
    build_graph(graph_repo_with_money)
    edges = _edges(graph_repo_with_money)
    contributions = {
        e["evidence_id"]: e for e in edges if e["transaction_type"] == "contributes_to"
    }
    assert set(contributions) == {"T1", "T2", "T3", "T4"}
    for e in contributions.values():
        assert e["edge_type"] == ""
        assert e["flow_type"] == "MONEY_CONTRIBUTION"
    # The weight keeps the existing coercion; the state records the source text.
    assert (contributions["T1"]["weight"], contributions["T1"]["flow_amount_state"]) == (
        "2500.0",
        "EXACT",
    )
    assert (contributions["T2"]["weight"], contributions["T2"]["flow_amount_state"]) == (
        "1000.0",
        "UNPARSEABLE",
    )
    assert (contributions["T3"]["weight"], contributions["T3"]["flow_amount_state"]) == (
        "-50.0",
        "NEGATIVE",
    )
    assert (contributions["T4"]["weight"], contributions["T4"]["flow_amount_state"]) == (
        "1.0",
        "UNKNOWN",
    )
    [bond] = [e for e in edges if e["transaction_type"] == "funds_asset"]
    assert (bond["edge_type"], bond["flow_type"], bond["target"]) == (
        "",
        "MONEY_FUNDING",
        "ASSET-1",
    )
    # Relationship edges carry empty flow columns.
    awards = [e for e in edges if e["edge_type"] == "awards_to"]
    assert awards and all(e["flow_type"] == e["transaction_type"] == "" for e in awards)


@pytest.mark.unit
def test_funds_asset_flow_still_counts_as_contract_value(graph_repo_with_money):
    build_graph(graph_repo_with_money)
    out = graph_repo_with_money / "data" / "staging" / "processed" / "graphs"
    with (out / "graph_metrics.csv").open(encoding="utf-8") as f:
        metrics = {m["node"]: m for m in csv.DictReader(f)}
    # underwrites (1,000,000) + funds_asset (1,000,000)
    assert float(metrics["PRIFA"]["contract_value_weight"]) == 2000000.0
    assert float(metrics["ASSET-1"]["contract_value_weight"]) == 1000000.0
    # contributions are not contract value
    assert float(metrics["Cmte X"]["contract_value_weight"]) == 0.0


@pytest.mark.unit
def test_money_row_requires_transaction_type_and_no_edge_type():
    with pytest.raises(ValueError):
        _add_edge([], {}, "A", "B", "funds_ngo", 1.0, "x.csv", "E1", flow_type="MONEY_FUNDING")
    with pytest.raises(ValueError):
        _add_edge([], {}, "A", "B", 1.0, flow_type="MONEY_FUNDING")  # type: ignore[arg-type]
