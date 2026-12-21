# ADR: Recursive Entity Canvas for the Corporate Intelligence Canvas

## Status

Proposed. Contract definition only. No canvas, renderer, query adapter or endpoint is
implemented by this ADR, and nothing has been benchmarked. Production authorization is
FALSE; `federation.json` stays `NON_PRODUCTION_DIAGNOSTIC`.

## Context

The Corporate Intelligence Canvas (CIC) is a planned graph workspace over the MoneySweep
entity network. A single canvas showing every entity and relationship becomes unreadable
well before it reaches corpus scale. The proposed remedy is that every entity node opens
its own nested canvas, centred on that entity, and that the user can keep descending.

Two ways of building that were on the table:

1. Maintain a diagram file per entity.
2. Generate each nested canvas from the canonical registry when it is opened.

The underlying data is a graph, not a tree. One company belongs to several investigation
groups, and corporate relationships form cycles. A file per entity would give the same
fact as many copies as there are diagrams that mention it, and each copy could drift.

The decision has to be made before the graph data contracts freeze. Adding recursion to a
contract that addresses canvases by group or by path would mean changing the address of
every saved workspace.

## Decision

1. **A nested canvas is a projection, not a document.** Each one is computed from the
   canonical registry by a bounded query. No per-entity Mermaid file is canonical.
2. **A workspace is addressed by canonical identity and nothing else.**
   `ews:<canonical_entity_id>`. The group it was opened from, the path taken and the
   projection shown are navigation state. An unresolved source manifestation is addressed
   as `mws:<source_manifestation_id>` and is never merged into an entity by name.
3. **One request shape serves every level.** Master, group and entity canvases use the
   same projection request and response; only `focus` differs.
4. **Every query is bounded and closes cycles.** Depth, node, edge and time budgets are
   mandatory fields with hard ceilings. An edge that returns to a visited node is reported
   once and not followed. Unlimited depth is reached by successive bounded queries.
5. **The canvas reads the registry and never writes it.** Layouts, annotations, bookmarks
   and navigation history live in a separate workspace store keyed by canonical identity.
   A relationship proposed from a canvas goes to a candidate store and waits for
   adjudication.
6. **Projections carry references, not copies.** An edge names its `assertion_id`,
   `flow_id` or membership reference and its evidence IDs. Evidence is fetched by ID.
7. **The contract reuses the kernel vocabularies.** `RelationshipFamily`, `NodeKind`,
   `CertificationState` and the binding evidence bases come from
   `moneysweep.entity_network` and `moneysweep.capital_control.resolution_core`. A test
   fails if the schema enums drift from them.

The contract is [`docs/CIC_REC_GRAPH_CONTRACT_V1.md`](../CIC_REC_GRAPH_CONTRACT_V1.md). The
schemas are in `schemas/cic_v1/`.

## Consequences

- A relationship verified in the registry appears in every canvas that includes either
  endpoint, on the next query at the new corpus revision. Nothing is edited twice.
- Saved workspaces survive registry updates, because they are keyed on identity and hold
  no facts.
- An entity with no registered relationships still has a workspace. It opens empty and
  says why, which exposes the evidence gap instead of hiding the entity.
- The renderer is not chosen here. The contract is renderer-neutral, and Mermaid is an
  interchange format produced from a projection, not the storage format.
- Two projections cannot be sourced from the kernel as it stands: partnerships and
  investigation-group membership. See "Open items".

## Alternatives rejected

- **A Mermaid file per entity.** Duplicates facts, cannot propagate an update, and at the
  stated corpus size would mean on the order of a hundred thousand files.
- **Addressing a nested canvas by path** (`master/WSP/HDR`). The same entity reached two
  ways would be two workspaces with separate layouts and annotations.
- **Unbounded expansion with a client-side cap.** The cost is paid before the cap applies,
  and a cap the server does not enforce is not a guarantee.

## Open items

- `feature/network-atlas-bounded-api-v1` holds an unmerged depth-1 neighbourhood endpoint
  (`network-atlas/1.0`). This contract is meant to supersede it and keeps its three guards:
  bounded results, edges unverified by default, and no node minted for a dangling endpoint.
  The branch has not been merged or changed.
- `partnerships` has no `RelationshipFamily`. Adding one is an enum change to the kernel and
  needs its own decision.
- Investigation groups are not modelled. `SectorMembership` is the nearest existing N:N
  structure. Whether groups are sectors, a new membership kind, or workspace-side
  collections is undecided.
- The contract has been checked against synthetic fixtures only. The corpus described in the
  CIC handoff is not in this repository.
