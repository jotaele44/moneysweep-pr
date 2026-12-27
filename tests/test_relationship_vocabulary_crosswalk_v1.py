"""V3: the relationship vocabulary crosswalk conserves every term the repository declares or emits."""

import copy
import json
from pathlib import Path

import pytest

from scripts.build_relationship_vocabulary_crosswalk import (
    KERNEL_MONEY_VERBS,
    MONEY_FLOW,
    OUT_JSON,
    OUT_MD,
    CrosswalkError,
    build_report,
    extract,
    is_canonical,
    load_crosswalk,
    main,
    render_markdown,
    validate_crosswalk,
)


@pytest.fixture(scope="module")
def inventory():
    return extract()


@pytest.fixture(scope="module")
def crosswalk():
    return load_crosswalk()


def test_every_term_and_dynamic_site_is_accounted_for(inventory, crosswalk):
    report = build_report(inventory, crosswalk)
    assert report["conserved"] is True
    assert report["unclassified"] == []
    assert report["unaccounted_dynamic_sites"] == []
    assert report["stale_mappings"] == []
    assert report["terms_mapped"] == report["terms_total"]


def test_an_unmapped_code_term_fails_the_check(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["vocabularies"]["code"].append("SECRETLY_CONTROLS")
    report = build_report(grown, crosswalk)
    assert report["conserved"] is False
    assert report["unclassified"] == ["code:SECRETLY_CONTROLS"]


def test_an_unaccounted_dynamic_site_fails_the_check(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["dynamic_sites"].append("scripts/new_emitter.py:edge_type")
    report = build_report(grown, crosswalk)
    assert report["conserved"] is False
    assert report["unaccounted_dynamic_sites"] == ["scripts/new_emitter.py:edge_type"]


def test_a_removed_term_is_reported_as_stale(inventory, crosswalk):
    shrunk = copy.deepcopy(inventory)
    shrunk["vocabularies"]["code"].remove("RESOLVED_AS")
    assert "code:RESOLVED_AS" in build_report(shrunk, crosswalk)["stale_mappings"]


def test_kernel_money_verbs_map_to_money_flow(crosswalk):
    concepts = crosswalk["concepts"]
    for term, mapping in crosswalk["mappings"][KERNEL_MONEY_VERBS].items():
        assert concepts[mapping["concept"]]["family"] == MONEY_FLOW, term


@pytest.mark.parametrize(
    "mutate,message",
    [
        (lambda c: c["concepts"]["AWARDS"].__setitem__("family", "PAYMENTS"), "unknown family"),
        (lambda c: c["concepts"]["AWARDS"].__setitem__("hub_class", "x"), "unknown hub class"),
        (
            lambda c: c["mappings"]["code"]["award"].__setitem__("concept", "NOPE"),
            "unknown concept",
        ),
        (lambda c: c["mappings"]["code"]["award"].__setitem__("match", "SORT_OF"), "match type"),
        (lambda c: c["mappings"]["code"]["related_to"].__setitem__("note", ""), "needs a note"),
        (lambda c: c["mappings"]["code"]["award"].__setitem__("inverse", "yes"), "inverse"),
        (
            lambda c: c["mappings"][KERNEL_MONEY_VERBS]["PAYS"].__setitem__("concept", "AWARDS"),
            "MONEY_FLOW",
        ),
        (
            lambda c: c.__setitem__("write_time_exceptions", {"scripts/x.py": "award"}),
            "write_time_exceptions",
        ),
    ],
)
def test_malformed_crosswalk_fails_closed(crosswalk, mutate, message):
    broken = copy.deepcopy(crosswalk)
    mutate(broken)
    with pytest.raises(CrosswalkError, match=message):
        validate_crosswalk(broken)


def test_extractor_resolves_computed_terms(inventory):
    code = set(inventory["vocabularies"]["code"])
    # IfExp in moneysweep/forensics/seed.py
    assert {"SUCCESSOR_OF", "CORPORATE_FAMILY_MEMBER"} <= code
    # passed through the *args wrapper in scripts/influence_graph_builder.py
    assert {"awards_to", "underwrites", "lobbies_for"} <= code
    # money rows pass their term as transaction_type, which is not a relationship key
    assert not {"contributes_to", "funds_asset", "funds_ngo"} & code
    # literal loop rows in scripts/download_gleif.py
    assert {"direct_parent", "ultimate_parent"} <= code
    # module-level *_EDGE_TYPE map in scripts/build_graph_export.py: both the mapped values
    # and the .get() default (the mapped value was missed before; Codex review on PR #744)
    assert {"PARENT_OF", "RELATED_TO"} <= code
    # no file paths or entity types leak in from unrelated variables
    assert not any("/" in t for t in code)
    assert "person" not in code


def test_committed_report_is_current():
    assert OUT_JSON.exists() and OUT_MD.exists()
    report = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    assert OUT_MD.read_text(encoding="utf-8") == render_markdown(report)
    assert main(["--check"]) == 0


def test_registry_is_where_the_docs_say():
    assert Path("registries/relationship_vocabulary_crosswalk_v1.yaml").exists()


# --- write-time vocabulary check ----------------------------------------------------


@pytest.mark.parametrize(
    "vocabulary,term,expected",
    [
        ("code", "OPERATES", True),  # the concept id, same direction
        ("code", "RECEIVES_CONTRACT", True),  # the canonical_v1 spelling, kept by the rule
        ("code", "operates", False),  # right concept, wrong spelling
        ("code", "award", False),
        ("code", "related_to", False),  # UNMAPPED
        ("code", "candidate_executes", False),  # NARROWER
        ("schemas/entity_parent_map.schema.json", "SUBSIDIARY_OF", False),  # inverse
        ("code", "NOT_A_TERM", False),
    ],
)
def test_canonical_spelling(crosswalk, vocabulary, term, expected):
    assert is_canonical(crosswalk, vocabulary, term) is expected


def test_no_mapping_is_a_conflict(crosswalk):
    # funded_at was the last CONFLICT; it became candidate_executes on 2026-12-22.
    conflicts = [
        f"{vocabulary}:{term}"
        for vocabulary, terms in crosswalk["mappings"].items()
        for term, mapping in terms.items()
        if mapping.get("match") == "CONFLICT"
    ]
    assert conflicts == []


def test_current_write_sites_are_all_excepted(inventory, crosswalk):
    report = build_report(inventory, crosswalk)
    assert report["write_time_violations"] == []
    assert sum(report["write_time_exceptions"].values()) == sum(
        len(terms) for terms in crosswalk["write_time_exceptions"].values()
    )


def test_a_legacy_term_at_a_new_file_fails_the_check(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["code_term_locations"]["award"].append("scripts/new_emitter.py")
    report = build_report(grown, crosswalk)
    assert report["conserved"] is True  # the term itself is mapped
    assert report["write_time_violations"] == ["scripts/new_emitter.py:award"]


def test_a_new_noncanonical_declared_term_fails_the_check(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["vocabularies"]["schemas/graph_edges.schema.json"].append("AWARDED_BY")
    extended = copy.deepcopy(crosswalk)
    extended["mappings"]["schemas/graph_edges.schema.json"]["AWARDED_BY"] = {
        "match": "EXACT",
        "concept": "AWARDS",
    }
    report = build_report(grown, extended)
    assert report["conserved"] is True
    assert report["write_time_violations"] == ["schemas/graph_edges.schema.json:AWARDED_BY"]


def test_a_canonical_term_at_a_new_file_passes(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["code_term_locations"]["OPERATES"].append("scripts/new_emitter.py")
    assert build_report(grown, crosswalk)["write_time_violations"] == []


def test_a_migrated_emitter_leaves_its_exception_stale(inventory, crosswalk):
    migrated = copy.deepcopy(inventory)
    migrated["code_term_locations"]["control"].remove("scripts/network_graph.py")
    report = build_report(migrated, crosswalk)
    assert "write_time:scripts/network_graph.py:control" in report["stale_mappings"]


def test_the_kernel_blocklist_is_not_a_write_site(crosswalk):
    assert KERNEL_MONEY_VERBS not in crosswalk["write_time_exceptions"]


@pytest.mark.parametrize(
    "vocabulary,term",
    [
        ("code", "FUNDED_BY"),  # EXACT to MONEY_FUNDING, still a money movement
        ("schemas/canonical_v1/edges.schema.json", "FUNDED_BY"),
        ("schemas/canonical_v1/edges.schema.json", "COLLECTS_REVENUE"),
    ],
)
def test_a_money_flow_term_is_never_canonical(crosswalk, vocabulary, term):
    assert is_canonical(crosswalk, vocabulary, term) is False


def test_a_money_edge_at_a_new_file_fails_the_check(inventory, crosswalk):
    grown = copy.deepcopy(inventory)
    grown["code_term_locations"]["FUNDED_BY"].append("scripts/new_emitter.py")
    report = build_report(grown, crosswalk)
    assert report["write_time_violations"] == ["scripts/new_emitter.py:FUNDED_BY"]


def test_migrated_political_finance_flows_are_not_relationship_terms(inventory, crosswalk):
    for term in ("DONATED_TO", "DISBURSED_TO", "TRANSFERRED_TO"):
        assert "moneysweep/political_finance/flow_graph.py" not in inventory[
            "code_term_locations"
        ].get(term, [])
    assert "moneysweep/political_finance/completion.py" not in crosswalk["write_time_exceptions"]
