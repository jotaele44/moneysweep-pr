"""Contract tests for the Corporate Intelligence Canvas REC schemas (cic_v1).

Positive fixtures must validate. Each negative case mutates a valid fixture into
something the contract forbids and must be rejected, either by the JSON Schema or
by the cross-record checks in ``moneysweep.validation.cic_rec_contract``.
"""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from moneysweep.capital_control.resolution_core import BINDING_BASES, CertificationState
from moneysweep.entity_network.models import NodeKind, RelationshipFamily
from moneysweep.validation import cic_rec_contract as rec

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = REPO_ROOT / "schemas" / "cic_v1"
FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "cic_v1"

SCHEMAS = (
    "entity_workspace_ref",
    "projection_request",
    "projection_response",
    "navigation_state",
    "mermaid_export_sidecar",
)
VALID_FIXTURES = (
    ("entity_workspace_ref", "entity_workspace_ref_valid.json"),
    ("projection_request", "projection_request_valid.json"),
    ("projection_response", "projection_response_valid.json"),
    ("projection_response", "projection_response_empty.json"),
    ("navigation_state", "navigation_state_valid.json"),
    ("mermaid_export_sidecar", "mermaid_export_sidecar_valid.json"),
)


def _schema(name):
    return json.loads((SCHEMA_DIR / f"{name}.schema.json").read_text(encoding="utf-8"))


def _fixture(name):
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def _errors(schema_name, document):
    jsonschema = pytest.importorskip("jsonschema")
    validator = jsonschema.Draft202012Validator(_schema(schema_name))
    return list(validator.iter_errors(document))


@pytest.fixture
def response():
    return _fixture("projection_response_valid.json")


@pytest.fixture
def request_doc():
    return _fixture("projection_request_valid.json")


@pytest.fixture
def nav():
    return _fixture("navigation_state_valid.json")


@pytest.fixture
def sidecar():
    return _fixture("mermaid_export_sidecar_valid.json")


@pytest.fixture
def mermaid_text():
    return (FIXTURE_DIR / "export_valid.mmd").read_text(encoding="utf-8")


# --- schemas and positive fixtures -------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_is_wellformed_and_closed(name):
    jsonschema = pytest.importorskip("jsonschema")
    schema = _schema(name)
    jsonschema.Draft202012Validator.check_schema(schema)
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) <= set(schema["properties"])


@pytest.mark.unit
@pytest.mark.parametrize("schema_name,fixture_name", VALID_FIXTURES)
def test_valid_fixture_conforms(schema_name, fixture_name):
    assert _errors(schema_name, _fixture(fixture_name)) == []


@pytest.mark.unit
def test_valid_fixtures_pass_cross_record_checks(response, request_doc, nav, sidecar, mermaid_text):
    assert rec.check_projection_response(response, request_doc) == []
    assert rec.check_projection_response(_fixture("projection_response_empty.json")) == []
    assert rec.check_navigation_state(nav) == []
    assert rec.check_mermaid_export(sidecar, mermaid_text) == []


@pytest.mark.unit
def test_schema_enums_track_the_kernel():
    """The contract reuses kernel vocabularies; it must not drift into its own."""
    props = _schema("projection_response")["properties"]
    node = props["nodes"]["items"]["properties"]
    relationship = props["edges"]["items"]["oneOf"][0]["properties"]
    assert set(node["node_kind"]["enum"]) == {kind.value for kind in NodeKind}
    assert set(node["identity_basis"]["enum"]) == {basis.value for basis in BINDING_BASES}
    assert set(relationship["family"]["enum"]) == {family.value for family in RelationshipFamily}
    assert set(relationship["state"]["enum"]) == {state.value for state in CertificationState}


# --- one canonical identity --------------------------------------------------------


@pytest.mark.unit
def test_same_entity_reached_through_two_groups_is_one_workspace(nav):
    """Group and path live in navigation history, never in the workspace reference."""
    alpha = "ews:entity_fixture_alpha"
    visits = [e for e in nav["tabs"][0]["history"] if e["focus"].get("workspace_ref") == alpha]
    assert len(visits) == 2 and [v["revisit"] for v in visits] == [False, True]
    assert rec.mermaid_id(alpha) == rec.mermaid_id(visits[1]["focus"]["workspace_ref"])


@pytest.mark.unit
def test_workspace_ref_cannot_carry_the_route_taken():
    document = _fixture("entity_workspace_ref_valid.json")
    document["opened_from_group"] = "group_fixture_one"
    assert _errors("entity_workspace_ref", document)


@pytest.mark.unit
@pytest.mark.parametrize(
    "document",
    [
        {
            "workspace_ref": "ews:entity_fixture_alpha",
            "kind": "canonical",
            "canonical_entity_id": "entity_fixture_beta",
        },
        {
            "workspace_ref": "mws:manifest_fixture_0001",
            "kind": "manifestation",
            "source_manifestation_id": "manifest_fixture_0002",
        },
    ],
)
def test_workspace_ref_must_encode_its_declared_id(document):
    """Schema-valid, but the reference and the declared id name different things."""
    assert _errors("entity_workspace_ref", document) == []
    assert rec.check_workspace_ref(document)
    assert rec.check_workspace_ref(_fixture("entity_workspace_ref_valid.json")) == []


@pytest.mark.unit
def test_manifestation_cannot_claim_a_canonical_id():
    document = {
        "workspace_ref": "mws:manifest_fixture_0001",
        "kind": "manifestation",
        "source_manifestation_id": "manifest_fixture_0001",
        "canonical_entity_id": "entity_fixture_alpha",
    }
    assert _errors("entity_workspace_ref", document)


@pytest.mark.unit
def test_same_name_is_two_nodes_not_one(response):
    labels = [node["label"] for node in response["nodes"]]
    assert labels.count("Fixture Beta LLC") == 2
    assert rec.check_projection_response(response) == []


@pytest.mark.unit
@pytest.mark.parametrize("basis", ["NAME_ONLY", "NORMALIZED_NAME_ONLY", "PROXIMITY_ONLY", "NONE"])
def test_canonical_node_rejects_non_binding_identity_basis(response, basis):
    response["nodes"][1]["identity_basis"] = basis
    assert _errors("projection_response", response)


@pytest.mark.unit
def test_one_workspace_cannot_be_two_nodes(response):
    response["nodes"].append(copy.deepcopy(response["nodes"][1]))
    assert any("more than one node" in p for p in rec.check_projection_response(response))


# --- bounded, cycle-safe traversal -------------------------------------------------


@pytest.mark.unit
@pytest.mark.parametrize("budget", ["depth", "node_budget", "edge_budget"])
def test_request_without_a_budget_is_rejected(request_doc, budget):
    del request_doc[budget]
    assert _errors("projection_request", request_doc)


@pytest.mark.unit
@pytest.mark.parametrize("field,value", [("depth", 5), ("node_budget", 501), ("edge_budget", 2001)])
def test_request_above_the_hard_ceiling_is_rejected(request_doc, field, value):
    request_doc[field] = value
    assert _errors("projection_request", request_doc)


@pytest.mark.unit
def test_response_larger_than_its_budget_is_rejected(response):
    response["budgets"]["node_budget"] = 2
    assert "node count exceeds node_budget" in rec.check_projection_response(response)


@pytest.mark.unit
def test_pinned_revision_must_be_the_revision_answered(response, request_doc):
    response["corpus_revision"] = "rev:" + "0" * 64
    assert _errors("projection_response", response) == []
    problems = rec.check_projection_response(response, request_doc)
    assert "response corpus_revision differs from the pinned revision" in problems
    request_doc["corpus_revision"] = "latest"
    assert rec.check_projection_response(response, request_doc) == []


@pytest.mark.unit
def test_cycle_is_closed_once_and_not_followed(response):
    closures = response["cycle_closures"]
    assert closures == [{"edge_ref": "e3", "revisits": "ews:entity_fixture_alpha"}]
    refs = [node["workspace_ref"] for node in response["nodes"]]
    assert refs.count("ews:entity_fixture_alpha") == 1


@pytest.mark.unit
def test_edge_to_a_node_outside_the_projection_is_rejected(response):
    response["edges"][0]["object"] = "ews:entity_fixture_absent"
    assert any("is not a node here" in p for p in rec.check_projection_response(response))


@pytest.mark.unit
def test_isolated_entity_is_navigable_and_says_why_it_is_empty():
    empty = _fixture("projection_response_empty.json")
    assert [n["workspace_ref"] for n in empty["nodes"]] == ["ews:entity_fixture_epsilon"]
    empty["empty_reason"] = None
    assert rec.check_projection_response(empty)


# --- provenance, money and time ----------------------------------------------------


@pytest.mark.unit
def test_relationship_without_an_assertion_id_is_rejected(response):
    del response["edges"][0]["assertion_id"]
    assert _errors("projection_response", response)


@pytest.mark.unit
def test_projection_cannot_embed_evidence_records(response):
    response["edges"][0]["evidence"] = [{"claim": "copied into the view"}]
    assert _errors("projection_response", response)


@pytest.mark.unit
@pytest.mark.parametrize("amount", [1250.0, 0, "1,250.00"])
def test_money_flow_amount_must_be_exact_or_unknown(response, amount):
    flow = response["edges"][3]
    assert flow["edge_class"] == "money_flow" and flow["amount"] is None
    flow["amount"] = amount
    assert _errors("projection_response", response)


@pytest.mark.unit
def test_money_flow_cannot_be_recast_as_an_ownership_relationship(response):
    flow = response["edges"][3]
    flow["family"] = "OWNERSHIP_CONTROL"
    assert _errors("projection_response", response)


@pytest.mark.unit
def test_dataset_coverage_is_not_a_time_basis(request_doc):
    request_doc["context"]["temporal"]["time_basis"] = "source_coverage"
    assert _errors("projection_request", request_doc)


@pytest.mark.unit
def test_unknown_validity_boundary_is_shown_not_dropped(response):
    lineage = response["edges"][1]
    assert lineage["valid_from"] is None and lineage["temporal_match"] == "unknown"
    assert lineage["operational_continuity"] == "NOT_ASSESSED"


@pytest.mark.unit
def test_unfiltered_edge_under_a_temporal_context_is_rejected(response):
    response["edges"][0]["temporal_match"] = "not_filtered"
    assert any("temporal_match" in p for p in rec.check_projection_response(response))


@pytest.mark.unit
def test_recorded_and_revalidated_confirmation_stay_distinct():
    adjudication = _schema("projection_response")["properties"]["edges"]["items"]["oneOf"][0]
    values = adjudication["properties"]["adjudication"]["enum"]
    assert {"RECORDED_CONFIRMED", "INDEPENDENTLY_REVALIDATED"} <= set(values)


# --- navigation state --------------------------------------------------------------


@pytest.mark.unit
def test_context_is_inherited_unless_marked_overridden(nav):
    first, second = nav["tabs"]
    assert all("overridden" not in e["context"] for e in first["history"])
    assert second["history"][1]["context"]["overridden"] == ["temporal"]


@pytest.mark.unit
def test_history_entry_keeps_viewport_and_selection(nav):
    entry = nav["tabs"][0]["history"][2]
    assert entry["viewport"] == {"x": 20.0, "y": -4.5, "zoom": 1.2}
    assert entry["selection"] == ["ews:entity_fixture_beta"]
    del entry["viewport"]
    assert _errors("navigation_state", nav)


@pytest.mark.unit
def test_navigation_cursor_and_split_must_point_at_real_targets(nav):
    nav["tabs"][0]["cursor"] = 9
    nav["tabs"][0]["split_with"] = "t9"
    problems = rec.check_navigation_state(nav)
    assert any("cursor" in p for p in problems) and any("split" in p for p in problems)


@pytest.mark.unit
def test_revisit_flag_must_match_history(nav):
    nav["tabs"][0]["history"][4]["revisit"] = False
    assert any("revisit" in p for p in rec.check_navigation_state(nav))


# --- Mermaid export ----------------------------------------------------------------


@pytest.mark.unit
def test_mermaid_export_declares_each_entity_once(sidecar, mermaid_text):
    for row in sidecar["id_map"]:
        assert mermaid_text.count(f"{row['mermaid_id']}[") == 1


@pytest.mark.unit
def test_mermaid_export_cannot_map_one_entity_to_two_nodes(sidecar):
    sidecar["id_map"].append({**sidecar["id_map"][0], "mermaid_id": "n000000000000"})
    assert any("more than one Mermaid node" in p for p in rec.check_mermaid_export(sidecar))


@pytest.mark.unit
def test_mermaid_export_refuses_click_statements(sidecar):
    sidecar["statements_emitted"].append("click")
    assert _errors("mermaid_export_sidecar", sidecar)


@pytest.mark.unit
@pytest.mark.parametrize(
    "line",
    [
        "click n56065e8263cb call run()",
        'click n56065e8263cb href "https://example.invalid"',
        "%%{init: {'securityLevel': 'loose'}}%%",
        'x["<img src=q onerror=run()>"]',
        'x["see javascript:run()"]',
    ],
)
def test_mermaid_text_with_active_content_is_rejected(mermaid_text, line):
    assert rec.scan_mermaid_text(mermaid_text) == []
    assert rec.scan_mermaid_text(mermaid_text + line + "\n")


@pytest.mark.unit
def test_mermaid_sidecar_is_bound_to_its_text(sidecar, mermaid_text):
    assert hashlib.sha256(mermaid_text.encode("utf-8")).hexdigest() == sidecar["mermaid_sha256"]
    assert rec.check_mermaid_export(sidecar, mermaid_text + "\n")
