"""Cross-record checks for the Corporate Intelligence Canvas REC contracts (cic_v1).

The JSON Schemas in ``schemas/cic_v1`` constrain one record at a time. The rules
here are the ones a schema cannot express: a projection is closed over its own
node set, respects its budgets, and closes cycles instead of following them; a
navigation history points at entries that exist; a Mermaid export maps each
workspace to exactly one stable identifier and contains no active content.

Stdlib-only and read-only. Nothing in this module queries or writes the registry;
it validates documents that some other component produced. Every function
returns a list of problems, empty when the document conforms.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

MERMAID_ID_HEX = 12

# Statement forms that would make an exported or imported diagram executable or
# let it reach outside the application. Matched case-insensitively.
_FORBIDDEN_MERMAID = (
    (re.compile(r"^\s*click\s", re.I | re.M), "click directive"),
    (re.compile(r"%%\{"), "init directive"),
    (re.compile(r"<[a-zA-Z/!]"), "HTML markup"),
    (re.compile(r"\bhref\b", re.I), "href"),
    (re.compile(r"\bjavascript:", re.I), "javascript: URL"),
    (re.compile(r"\bcallback\b", re.I), "callback"),
    (re.compile(r"https?://", re.I), "external URL"),
)


def mermaid_id(workspace_ref: str) -> str:
    """Stable Mermaid node identifier for a workspace reference.

    Derived from the reference alone, so the same entity has the same node
    identifier in every export, whichever group or path it was reached through.
    """
    digest = hashlib.sha256(workspace_ref.encode("utf-8")).hexdigest()
    return "n" + digest[:MERMAID_ID_HEX]


def check_workspace_ref(document: dict[str, Any]) -> list[str]:
    """Return contract violations in an entity workspace reference document.

    The reference must be exactly the prefix for its kind followed by the
    identifier the document declares, so one document cannot name two identities.
    """
    if document["kind"] == "canonical":
        expected = "ews:" + document["canonical_entity_id"]
    else:
        expected = "mws:" + document["source_manifestation_id"]
    if document["workspace_ref"] != expected:
        return [f"workspace_ref {document['workspace_ref']} does not encode its declared id"]
    return []


def _duplicates(values: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    dupes: list[Any] = []
    for value in values:
        if value in seen and value not in dupes:
            dupes.append(value)
        seen.add(value)
    return dupes


def check_projection_response(
    response: dict[str, Any], request: dict[str, Any] | None = None
) -> list[str]:
    """Return contract violations in a projection response."""
    problems: list[str] = []
    nodes = response["nodes"]
    edges = response["edges"]
    budgets = response["budgets"]
    refs = [node["workspace_ref"] for node in nodes]
    known = set(refs)

    for ref in _duplicates(refs):
        problems.append(f"workspace {ref} appears as more than one node")
    for edge_ref in _duplicates([edge["edge_ref"] for edge in edges]):
        problems.append(f"edge {edge_ref} appears more than once")

    if len(nodes) > budgets["node_budget"]:
        problems.append("node count exceeds node_budget")
    if len(edges) > budgets["edge_budget"]:
        problems.append("edge count exceeds edge_budget")
    for node in nodes:
        if node["depth"] > budgets["depth"]:
            problems.append(f"node {node['workspace_ref']} lies beyond the depth budget")

    focus = response["focus"]
    if focus["scope"] == "entity":
        roots = [node for node in nodes if node["depth"] == 0]
        if [node["workspace_ref"] for node in roots] != [focus["workspace_ref"]]:
            problems.append("an entity projection has exactly one depth-0 node: its focus")

    filtered = response["context"]["temporal"]["mode"] != "none"
    for edge in edges:
        for end in ("subject", "object"):
            if edge[end] not in known:
                problems.append(f"edge {edge['edge_ref']} {end} {edge[end]} is not a node here")
        if edge["subject"] == edge["object"]:
            problems.append(f"edge {edge['edge_ref']} is a self relationship")
        if filtered == (edge["temporal_match"] == "not_filtered"):
            problems.append(f"edge {edge['edge_ref']} temporal_match disagrees with the context")

    edge_refs = {edge["edge_ref"] for edge in edges}
    for closure in response["cycle_closures"]:
        if closure["edge_ref"] not in edge_refs:
            problems.append(f"cycle closure {closure['edge_ref']} is not an edge here")
        if closure["revisits"] not in known:
            problems.append(f"cycle closure revisits unknown node {closure['revisits']}")
    for item in response["frontier"]:
        if item["workspace_ref"] not in known:
            problems.append(f"frontier node {item['workspace_ref']} is not a node here")

    if bool(edges) == (response["empty_reason"] is not None):
        problems.append("empty_reason is set exactly when the projection has no edges")

    if request is not None:
        for key in ("focus", "projection", "context"):
            if response[key] != request[key]:
                problems.append(f"response {key} differs from the request")
        for key in ("depth", "node_budget", "edge_budget"):
            if budgets[key] > request[key]:
                problems.append(f"response {key} exceeds what was requested")
        pinned = request["corpus_revision"]
        if pinned != "latest" and response["corpus_revision"] != pinned:
            problems.append("response corpus_revision differs from the pinned revision")
    return problems


def _focus_key(focus: dict[str, Any]) -> tuple[str, str]:
    return focus["scope"], focus.get("workspace_ref") or focus.get("group_id") or ""


def check_navigation_state(state: dict[str, Any]) -> list[str]:
    """Return contract violations in a navigation state document."""
    problems: list[str] = []
    tabs = state["tabs"]
    tab_ids = [tab["tab_id"] for tab in tabs]
    for tab_id in _duplicates(tab_ids):
        problems.append(f"tab {tab_id} is defined more than once")
    if state["active_tab"] not in tab_ids:
        problems.append("active_tab does not name a tab")

    for tab in tabs:
        history = tab["history"]
        if tab["cursor"] >= len(history):
            problems.append(f"tab {tab['tab_id']} cursor points past its history")
        other = tab.get("split_with")
        if other is not None and (other == tab["tab_id"] or other not in tab_ids):
            problems.append(f"tab {tab['tab_id']} is split with a tab that cannot be shown")
        for entry_id in _duplicates([entry["entry_id"] for entry in history]):
            problems.append(f"history entry {entry_id} is repeated in tab {tab['tab_id']}")
        earlier: set[tuple[str, str]] = set()
        for entry in history:
            key = _focus_key(entry["focus"])
            if entry["revisit"] != (key in earlier):
                problems.append(f"history entry {entry['entry_id']} has the wrong revisit flag")
            earlier.add(key)
    return problems


def check_mermaid_export(sidecar: dict[str, Any], mermaid_text: str | None = None) -> list[str]:
    """Return contract violations in a Mermaid export sidecar and, if given, its text."""
    problems: list[str] = []
    id_map = sidecar["id_map"]
    for ref in _duplicates([row["workspace_ref"] for row in id_map]):
        problems.append(f"workspace {ref} is mapped to more than one Mermaid node")
    for node_id in _duplicates([row["mermaid_id"] for row in id_map]):
        problems.append(f"Mermaid node {node_id} stands for more than one workspace")
    for row in id_map:
        if row["mermaid_id"] != mermaid_id(row["workspace_ref"]):
            problems.append(f"Mermaid node {row['mermaid_id']} is not derived from its workspace")

    declared = {row["mermaid_id"] for row in id_map}
    mapped_refs = {row["workspace_ref"] for row in id_map}
    for edge in sidecar["edges"]:
        for end in ("from", "to"):
            if edge[end] not in declared:
                problems.append(f"edge {edge['registry_ref']} {end} {edge[end]} is not declared")

    parents = {sub["subgraph_id"]: sub["parent"] for sub in sidecar["subgraphs"]}
    for sub_id in _duplicates([sub["subgraph_id"] for sub in sidecar["subgraphs"]]):
        problems.append(f"subgraph {sub_id} is defined more than once")
    for sub in sidecar["subgraphs"]:
        if sub["workspace_ref"] not in mapped_refs:
            problems.append(f"subgraph {sub['subgraph_id']} centres on an unmapped workspace")
        seen: set[str] = set()
        cursor: str | None = sub["subgraph_id"]
        while cursor is not None:
            if cursor in seen or cursor not in parents:
                problems.append(
                    f"subgraph {sub['subgraph_id']} has a broken or cyclic parent chain"
                )
                break
            seen.add(cursor)
            cursor = parents[cursor]

    registry_refs = {edge["registry_ref"] for edge in sidecar["edges"]}
    for ref in sidecar["cycle_closures"]:
        if ref not in registry_refs:
            problems.append(f"cycle closure {ref} is not an exported edge")

    if mermaid_text is not None:
        digest = hashlib.sha256(mermaid_text.encode("utf-8")).hexdigest()
        if digest != sidecar["mermaid_sha256"]:
            problems.append("mermaid_sha256 does not match the Mermaid text")
        problems.extend(scan_mermaid_text(mermaid_text))
    return problems


def scan_mermaid_text(mermaid_text: str) -> list[str]:
    """Return the active-content forms found in Mermaid text; empty when inert.

    Applies to generated exports and, unchanged, to text offered for import:
    imported diagrams are data and are never executed.
    """
    return [
        f"Mermaid text contains a {label}"
        for pattern, label in _FORBIDDEN_MERMAID
        if pattern.search(mermaid_text)
    ]
