# CIC Recursive Entity Canvas — Graph Contract v1

**Status:** proposed contract. No implementation, no measured performance.
**Baseline main:** `1747fa341228cc70385840d6b92c9dbccb596966`
**Decision record:** [`docs/adr/ADR_CIC_RECURSIVE_ENTITY_CANVAS.md`](adr/ADR_CIC_RECURSIVE_ENTITY_CANVAS.md)
**Schemas:** `schemas/cic_v1/` · **Checks:** `moneysweep/validation/cic_rec_contract.py` ·
**Tests:** `tests/test_cic_rec_contracts.py`

This document defines the data contracts the Recursive Entity Canvas (REC) needs before any
canvas code is written: how a workspace is addressed, what a projection query asks for and
returns, how navigation state is kept, how traversal stays bounded, how updates propagate,
how time and filters carry into nested canvases, and how a recursive selection is exported
to Mermaid.

It builds on the entity-network kernel
([`docs/ENTITY_NETWORK_KERNEL_V1.md`](ENTITY_NETWORK_KERNEL_V1.md)) and does not change it.

## Terms

| Term | Meaning |
|---|---|
| Registry | The canonical entity and relationship records: entities, `RelationshipAssertion`, `MoneyFlowObservation`, `SectorMembership`, and their evidence. |
| Projection | A bounded subgraph computed from the registry for one focus, one perspective and one context. A view, holding references only. |
| Workspace | Everything the user keeps about one focus: layout, annotations, history. Stored apart from the registry. |
| Focus | What a canvas is centred on: the master corpus, a group, or one entity. |
| Context | The temporal setting and filters a canvas applies. |
| Corpus revision | A content hash of the registry tables a projection was computed from. |

## A. Entity workspace identifier

Schema: `schemas/cic_v1/entity_workspace_ref.schema.json`

```text
ews:<canonical_entity_id>          canonical entity
mws:<source_manifestation_id>      unresolved source manifestation
```

- The canonical entity ID is used exactly as the registry issues it. Both ID forms in this
  repository fit: `entity_<hex>` (`schemas/canonical_v1`) and `ENT_<KIND>_<id>`
  (`schemas/graph_nodes.schema.json`).
- The reference is exactly the prefix plus the declared ID. The schema cannot compare two
  fields, so `check_workspace_ref` rejects a document whose reference and ID disagree.
- The reference contains nothing else. The schema is closed, so a field recording the group
  or path cannot be added to it.
- Opening an entity from two different groups yields the same reference, the same saved
  layout and the same annotations.
- A source manifestation has its own navigable workspace. It becomes an entity only through
  `resolution_core` adjudication. A shared or similar name is never sufficient, and two
  entities with the same display name are two nodes.
- A canonical node must state a binding identity basis (`BINDING_BASES`). Name-only,
  normalized-name, proximity and count-equality bases are not accepted values.

## B. Projection contract

Schemas: `projection_request.schema.json`, `projection_response.schema.json`
(`schema_version: "cic-projection/1.0"`)

### Request

| Field | Rule |
|---|---|
| `focus` | `{scope: master}`, `{scope: group, group_id}` or `{scope: entity, workspace_ref}` |
| `projection` | one perspective (table below) |
| `depth` | required, 0–4 |
| `node_budget` | required, 1–500 |
| `edge_budget` | required, 1–2000 |
| `time_budget_ms` | optional, 50–10000 |
| `context` | required (section F) |
| `corpus_revision` | `rev:<sha256>` to reproduce a view, or `latest` |
| `expand_from` | optional; frontier nodes to expand one hop in place (inline expansion) |

There is no unbounded form. The ceilings are placeholders chosen to keep a response
renderable. They are to be replaced by measured values once the target machine has been
benchmarked.

### Response

| Field | Content |
|---|---|
| `nodes` | workspace reference, label, kind, identity state and basis, depth from focus, group memberships |
| `edges` | one of three classes, each with endpoints, predicate, state, adjudication, validity interval and evidence IDs |
| `frontier` | nodes with relationships not yet loaded, with the count remaining |
| `cycle_closures` | edges that return to a node already visited |
| `truncated` | which budget, if any, stopped the traversal: depth, nodes, edges, time |
| `coverage` | `REGISTRY_ADJUDICATED`, `LEGACY_UNVERIFIED` or `MIXED` |
| `empty_reason` | set exactly when there are no edges |

Edge classes are kept apart, following the kernel's money-flow boundary:

| Class | Registry record | Required reference |
|---|---|---|
| `relationship` | `RelationshipAssertion` | `assertion_id`, `family` |
| `money_flow` | `MoneyFlowObservation` | `flow_id`; `amount` as exact decimal string or null |
| `membership` | `SectorMembership` | `membership_ref` |

An edge carries evidence IDs. It never carries the evidence record. `adjudication`
separates a confirmation recorded in the registry (`RECORDED_CONFIRMED`) from evidence that
was re-checked (`INDEPENDENTLY_REVALIDATED`), and both from `CANDIDATE`, `UNVERIFIED` and
`CONTRADICTED`.

Associations found by graph algorithms (shortest path, shared neighbour, centrality) are not
edges and have no place in a projection response. They need a separate, clearly labelled
result type, which this version does not define.

### Perspectives

Each perspective is a filter over the same registry. None has its own store.

| `projection` | Drawn from | What it must not imply |
|---|---|---|
| `overview` | all classes, one hop | — |
| `corporate_lineage` | `IDENTITY_LINEAGE` | that a successor continued the predecessor's operations |
| `ownership` | `OWNERSHIP_CONTROL` | that a parent is the beneficial owner; that a contract is ownership |
| `financial` | `money_flow` edges only | a total across datasets; an amount where none is recorded |
| `pr_nexus` | `FACILITY` relationships to facility and place nodes | that an entity and its facility are the same thing |
| `operational_continuity` | relationships carrying an explicit continuity classification | continuity inferred from lineage |
| `timeline` | the same edges ordered by validity and event dates | that dataset coverage is an operating period |
| `cross_group` | `membership` edges | that shared membership is shared ownership or coordination |
| `evidence` | source manifestations and evidence IDs for the focus | that recorded confirmation is independent verification |
| `partnerships` | **not yet sourced** | — |

`partnerships` returns an empty projection with `empty_reason: PROJECTION_NOT_YET_SOURCED`
until the kernel has a relationship family for it. Group focus has the same limitation:
investigation groups are not modelled in the registry.

## C. Navigation state

Schema: `navigation_state.schema.json` (`schema_version: "cic-navigation/1.0"`)

### States

```text
MASTER ──ENTER──▶ GROUP ──ENTER──▶ ENTITY(workspace_ref, projection)
                                      │  ▲
                                      └──┘  ENTER on any node: another ENTITY
```

Overlays on any state: `INSPECTING`, `LOADING`, `EMPTY`, `TRUNCATED`, `STALE`, `ERROR`.

### Events

| Event | Effect |
|---|---|
| `SELECT(ref)` | Sets selection and opens the inspector. No navigation, no history entry. |
| `ENTER(ref)` | Pushes a history entry for `ENTITY(ref)`; entries after the cursor are dropped. Context is inherited. |
| `EXPAND(ref)` / `COLLAPSE(ref)` | Inline: adds or removes one hop around `ref` in the current canvas. Changes `expanded`, not history. |
| `BACK` / `FORWARD` | Moves the cursor. Restores viewport, selection and expanded set from the entry. |
| `BREADCRUMB(i)` | Moves the cursor to entry `i`. |
| `OPEN_TAB(ref)` | New tab whose first entry is `ENTITY(ref)` with the inherited context. |
| `SPLIT(tab)` | Shows another tab beside this one. Each side keeps its own history and context. |
| `SET_PROJECTION`, `SET_TIME`, `SET_FILTER` | Changes the current entry; marks changed context fields as overridden. |
| `BOOKMARK(ref)` | Adds or removes a workspace reference from bookmarks. |
| `CORPUS_REVISED` | Marks entries at an older revision `STALE` (section E). |
| `CANCEL` | Abandons a query in `LOADING`; the canvas keeps what it had. |
| `DRAG(ref)` | Changes saved layout only. |

Single activation selects and a distinct second gesture enters (double-click, or double-tap
on touch), so that selecting an entity never navigates by accident.

### History entry

Each entry stores focus, projection, context, viewport, selection, expanded set, overlay and
the corpus revision it was drawn from. That is what makes "back" return to the same place at
the same zoom with the same node selected.

Entering an entity that is already earlier in the history is a **revisit**: a new entry on
the same workspace, flagged `revisit: true`. It is how cyclic navigation
(A → B → C → A) stays finite in meaning while the history remains an honest record of the
route.

## D. Cycle-safe bounded traversal

The traversal a conforming query adapter performs:

1. Start a breadth-first search at the focus with an empty visited set keyed on workspace
   reference.
2. Take candidate edges for the current node from the registry, filtered by projection and
   context, in ascending order of their registry ID. The order makes the output of a
   truncated query reproducible.
3. For each edge whose other endpoint is unvisited, add the node and the edge. If the other
   endpoint is already visited and the edge is new, add the edge and record it in
   `cycle_closures`. Do not expand the endpoint again.
4. Skip an edge whose other endpoint is not a registry record. No node is created for a
   dangling reference.
5. Stop at the first budget reached and set the matching `truncated` flag. Any node left
   with unloaded edges goes into `frontier` with the count.
6. Stop when cancelled.

A node appears once per response however many paths reach it. The response is finite for any
graph because the visited set only grows and every budget is finite.

Unlimited logical depth comes from the user entering or expanding again, which issues a new
bounded query. No single query is recursive without limit.

`moneysweep/validation/cic_rec_contract.py::check_projection_response` verifies the
properties a response must have: unique nodes, edges closed over the node set, budgets
respected, one depth-0 node for an entity focus, cycle closures and frontier referring to
real members, and `empty_reason` consistent with the edge list. Given the request, it also
checks that a pinned `corpus_revision` is the revision answered; `latest` accepts any.

## E. Shared invalidation

- `corpus_revision` is a hash over the registry tables. Every projection response states the
  revision it was computed from.
- A projection may be cached under
  `(focus, projection, context, depth, budgets, corpus_revision)`.
- When the registry reaches a new revision, the change set is the entities and the endpoints
  of the assertions, flows and memberships that differ. A cached projection is stale when
  its node set intersects the change set. Everything else remains valid.
- An open canvas whose projection is stale is marked `STALE` and re-queried. It is not
  redrawn from a private copy.
- Workspace data (layout positions, annotations, bookmarks, history) is keyed on workspace
  reference and holds no facts, so a registry update cannot invalidate it. A saved position
  for an entity that no longer exists is kept and shown as orphaned, not deleted.
- A workspace snapshot pins a `corpus_revision` so an investigation can be reproduced as it
  was seen.
- A relationship proposed from a canvas is written to a candidate store. It is shown as
  `CANDIDATE` and reaches the registry only through adjudication under separate authority.
  No canvas operation writes the registry.

How the change set is computed, and at what granularity revisions are cut, is left to the
query-adapter vector.

## F. Temporal and filter inheritance

The context object:

```json
{
  "temporal": {"mode": "as_of", "as_of": "2020-06-30", "time_basis": "valid_interval"},
  "evidence": [],
  "relationship_families": [],
  "pr_nexus": "any",
  "overridden": []
}
```

- `ENTER`, `OPEN_TAB` and `SPLIT` copy the context of the canvas they came from. A nested
  canvas opened while viewing 2015 shows 2015.
- Changing a field in the nested canvas records it in `overridden`, so the interface can
  show which settings are inherited and which are local.
- `time_basis` is one of `valid_interval`, `event_date`, `effective_date`,
  `publication_date`, `observation_date`. Source dataset coverage is not offered as a basis,
  because the years a dataset covers are not evidence of when something operated.
- A validity boundary may be null, meaning unknown. Against a temporal context an edge is
  `in`, or `unknown` when a missing boundary prevents a decision. Edges that are definitely
  outside are omitted. Unknown edges are returned and flagged, never dropped silently and
  never treated as current.
- With `mode: none`, every edge is `not_filtered`.

## G. Recursive Mermaid export

Schema: `mermaid_export_sidecar.schema.json` (`schema_version: "cic-mermaid-export/1.0"`)

An export is generated text. It is never the stored form of a canvas.

- One `flowchart`. The root canvas and each selected nested canvas become nested `subgraph`
  blocks.
- A node identifier is `n` plus the first 12 hex characters of the SHA-256 of the workspace
  reference. The same entity therefore has the same identifier in every export.
- An entity is declared once, in the outermost block that contains it, and referred to by
  identifier everywhere else. Recursion over a cyclic graph produces a finite diagram.
- Labels are human-readable and escaped. Status is shown with `classDef` and edge style.
- The exporter writes only these statement kinds: `flowchart`, `subgraph`, `end`, node,
  edge, `classDef`, `class`. It never writes `click`, links, init directives or HTML.

The JSON sidecar holds what Mermaid cannot: the identifier map, the registry reference and
adjudication of every edge, the subgraph tree, the context, the corpus revision, whether the
export was truncated, which edges close cycles, and the SHA-256 of the `.mmd` text.

`scan_mermaid_text` applies the same exclusion list to any Mermaid text. It is intended for
the import path as well: imported text is data to be parsed and staged, and is not executed.
Import itself is outside this contract version.

## Invariants and where each is enforced

| Invariant | Enforced by |
|---|---|
| One canonical identifier across all canvases | closed `entity_workspace_ref` schema; unique-node check; stable Mermaid ID |
| Multiple projections of one entity, one registry | single request/response shape; edges are references |
| No duplicated canonical evidence | closed edge schema: `evidence_ids` only |
| No identity merge on name similarity | `identity_basis` restricted to binding bases; same-name fixture |
| No assumed corporate or operational continuity | `operational_continuity` set only by explicit assertion |
| Cycle-aware recursion | `cycle_closures`; unique-node check; revisit flag |
| Resource-bounded expansion | mandatory budgets with ceilings; budget check |
| Entities without relationships stay navigable | `empty_reason`; empty-projection fixture |
| Canonical updates reach every projection | `corpus_revision` on every response; section E |
| Workspace changes never alter evidence | navigation state is a separate document with no fact fields |

## Not covered by this version

Rendering engine, layout, the query adapter and its indexes, the candidate store, Mermaid
import, algorithmic discovery results, financial reconciliation, performance thresholds, and
native application integration. Each is a later vector.
