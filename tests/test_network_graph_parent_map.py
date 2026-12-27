"""Parent-map overlay in scripts/network_graph.py.

Instrumentality rows are owner-to-child ``control`` edges. P3 and concession
operator rows are ``operates`` edges from the operator to the owner it
operates for (canonical concept OPERATES), not owner-to-operator control.
"""

from __future__ import annotations

from collections import Counter

import networkx as nx
import pandas as pd

from scripts import network_graph as ng

COLUMNS = [
    "relation_id",
    "parent_entity_id",
    "child_entity_id",
    "relationship_type",
    "source_id",
    "evidence_tier",
    "confidence",
    "notes",
]


def _frame(rows: list[tuple[str, str, str, str]]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "relation_id": rid,
                "parent_entity_id": parent,
                "child_entity_id": child,
                "relationship_type": rel,
                "source_id": "test",
                "evidence_tier": "T2",
                "confidence": "0.85",
                "notes": "",
            }
            for rid, parent, child, rel in rows
        ],
        columns=COLUMNS,
    )


def test_operator_row_is_operates_from_operator_to_owner() -> None:
    G = nx.DiGraph()
    added = ng.add_parent_map_edges(G, _frame([("R1", "OWNER", "OPERATOR", "P3_OPERATOR_OF")]))

    assert added == 1
    assert G.has_edge("OPERATOR", "OWNER")
    assert not G.has_edge("OWNER", "OPERATOR")
    edge = G.edges["OPERATOR", "OWNER"]
    assert edge["edge_type"] == "operates"
    assert edge["relationship_type"] == "P3_OPERATOR_OF"
    assert edge["relation_id"] == "R1"
    assert G.nodes["OWNER"]["node_type"] == "parent_entity"
    assert G.nodes["OPERATOR"]["node_type"] == "operator_entity"


def test_concession_operator_is_operates() -> None:
    G = nx.DiGraph()
    ng.add_parent_map_edges(G, _frame([("R1", "OWNER", "OP", "CONCESSION_OPERATOR_OF")]))
    assert G.edges["OP", "OWNER"]["edge_type"] == "operates"


def test_instrumentality_row_stays_control_from_parent_to_child() -> None:
    G = nx.DiGraph()
    ng.add_parent_map_edges(G, _frame([("R1", "STATE", "AGENCY", "INSTRUMENTALITY_OF")]))

    assert G.edges["STATE", "AGENCY"]["edge_type"] == "control"
    assert G.nodes["AGENCY"]["node_type"] == "controlled_entity"


def test_unwired_types_are_skipped() -> None:
    G = nx.DiGraph()
    added = ng.add_parent_map_edges(G, _frame([("R1", "P", "C", "SUBSIDIARY_OF")]))
    assert added == 0
    assert G.number_of_edges() == 0


def test_existing_vendor_node_is_not_retyped() -> None:
    G = nx.DiGraph()
    G.add_node("OPERATOR", node_type="vendor", label="OPERATOR")
    ng.add_parent_map_edges(G, _frame([("R1", "OWNER", "OPERATOR", "P3_OPERATOR_OF")]))
    assert G.nodes["OPERATOR"]["node_type"] == "vendor"


def test_committed_parent_map_wires_three_operators_and_seventeen_controls() -> None:
    G = nx.DiGraph()
    parent_map = ng.load_parent_map(ng.PROJECT_ROOT)
    assert parent_map is not None

    added = ng.add_parent_map_edges(G, parent_map)

    counts = Counter(d["edge_type"] for _, _, d in G.edges(data=True))
    assert added == 20
    assert counts == {"control": 17, "operates": 3}
    for _, _, d in G.edges(data=True):
        if d["edge_type"] == "operates":
            assert d["relationship_type"] in ng.PARENT_MAP_OPERATOR_TYPES
