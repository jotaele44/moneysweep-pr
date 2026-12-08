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
    assert {"awards_to", "underwrites", "funds_ngo"} <= code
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
