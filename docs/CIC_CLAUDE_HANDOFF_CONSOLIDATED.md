# Corporate Intelligence Canvas — consolidated handoff

**Consolidated:** 2026-12-21, against `main` `1747fa341228cc70385840d6b92c9dbccb596966`.
**Production authorization:** FALSE. **Certification:** WITHHELD pending independent review.

This file joins the Corporate Intelligence Canvas (CIC) handoff with the Recursive Entity
Canvas (REC) architectural addendum, so that later sessions work from one document.

## Provenance of this document

| Part | Source | State |
|---|---|---|
| Handoff §1 to the first part of §9 | operator's original handoff | **NOT RECEIVED.** Not in this repository on any branch, and not in the session that produced this file. |
| Handoff §9 (final two rules) to §23 | operator message, 2026-12-21 | Reproduced below as received. |
| REC addendum | operator message, 2026-12-21 | Reproduced below as received. |
| Baseline findings, vector re-sequencing, open blockers | this consolidation | Written here; each finding states how it was established. |

Until §1–§9 are supplied, anything they define (scope, the PR-MIIOC corpus description,
investigation groups, visual requirements) is unknown to this document and must not be
assumed.

## Baseline findings (V00, partial)

Established by reading this repository at the commit above and the tips of all 82 remote
branches.

| Handoff expectation | Finding |
|---|---|
| Canonical MoneySweep repository | `jotaele44/moneysweep-pr`. `federation.json`: `NON_PRODUCTION_DIAGNOSTIC`, pause lock required. |
| Existing CIC code or documents | None on any branch before this change. |
| PR-MIIOC artifacts | None in the repository. Hashes and cardinalities cannot be re-verified here. |
| 109,305-entity baseline | Not in the repository. The committed `canonical_v1` graph is 217 nodes and 66 edges (`reports/canonical_v1_graph_summary.md`). |
| Droplet QA builds and concurrent Droplet development | Not visible from the repository. Not inspected. |
| Existing GUI | `dashboard/` (React 19, Vite). `RelationshipGraph.jsx` is a flat list of edges. No graph or Mermaid library is installed. |
| Existing graph semantics | `moneysweep/entity_network` (kernel v1), `moneysweep/capital_control/resolution_core`, `schemas/canonical_v1`. |
| Related unmerged work | `feature/network-atlas-bounded-api-v1`: a depth-1 neighbourhood endpoint, schema `network-atlas/1.0`. |

V00 is therefore **not complete**. The items marked not visible or not in the repository are
open blockers, listed at the end.

## REC addendum (as received)

> **CLAUDE CODE — CIC ARCHITECTURAL ADDENDUM: Recursive Entity Canvas (REC)**
>
> Extend the Corporate Intelligence Canvas specification with recursive, entity-centered
> graph navigation.
>
> **Mandatory architecture.** Every canonical entity must support a dynamically generated
> nested intelligence canvas accessible directly from its node. The nested canvas must be
> centered on the selected entity and provide independently selectable projections for
> corporate lineage, ownership, financial relationships, operational continuity, Puerto Rico
> nexus, partnerships, historical events, cross-group connections and supporting evidence.
> Do not create independent canonical Mermaid files for each entity. Generate
> Mermaid-compatible projections from the canonical graph query layer.
>
> **Invariants.** One canonical entity identifier across all canvases. Multiple graph
> projections per entity. Shared relationship registry. No duplicated canonical evidence. No
> identity merges based solely on name similarity. No assumption of corporate or operational
> continuity. Recursive navigation must be cycle-aware. Graph expansion must remain
> resource-bounded. Entities without registered relationships must remain navigable.
> Canonical updates must propagate to all affected projections. Workspace modifications must
> not modify canonical evidence.
>
> **Required interaction.** Single-click entity selection. Double-click nested canvas
> navigation. Inline relationship expansion. Breadcrumb navigation. Back and forward
> navigation. Restore previous viewport and selection. Separate workspace tabs. Split-canvas
> comparison. Entity bookmarks. Contextual relationship filters. Temporal and filter
> inheritance. Recursive Mermaid export with structured JSON sidecar.
>
> **Execution vectors.** 1. Extend graph projection contracts. 2. Define canonical entity
> workspace identifiers. 3. Implement recursive entity-centered queries. 4. Implement
> cycle-safe traversal. 5. Implement nested canvas routing. 6. Implement navigation history
> and breadcrumbs. 7. Implement inline and nested expansion. 8. Implement viewport
> restoration. 9. Implement temporal and filter inheritance. 10. Implement shared graph
> invalidation. 11. Implement recursive Mermaid export. 12. Test cross-group identity
> consistency. 13. Test isolated entities and missing evidence. 14. Benchmark deep navigation
> and long sessions. 15. Integrate into isolated MoneySweep native QA.
>
> **Acceptance criteria.** Opening the same canonical entity through different corporate
> groups must resolve to the same underlying entity workspace. Users must be able to
> navigate recursively through the entire accessible corpus without losing their
> investigative context. A verified relationship update must appear in every affected graph
> projection without manual duplication.
>
> Preserve the original CIC handoff and all existing governance constraints. Production
> authorization remains FALSE.

Further capabilities named with the addendum: persistent breadcrumbs, navigation history,
split canvas, entity bookmarks, cycle detection, temporal inheritance, filter inheritance,
workspace snapshots, empty entity canvas, recursive export. Touch equivalents: double-tap to
enter, long-press for the contextual menu.

### REC status after this change

| Addendum vector | State |
|---|---|
| 1. Extend graph projection contracts | Contract defined: `schemas/cic_v1/projection_*.schema.json` |
| 2. Define canonical entity workspace identifiers | Contract defined: `entity_workspace_ref.schema.json` |
| 3–4. Recursive queries, cycle-safe traversal | Specified (contract §D); response checks implemented; **query adapter not implemented** |
| 5–9. Routing, history, expansion, viewport, inheritance | State contract defined (`navigation_state.schema.json`, contract §C, §F); **no UI** |
| 10. Shared graph invalidation | Specified (contract §E); **not implemented** |
| 11. Recursive Mermaid export | Sidecar contract and text safety scan defined; **exporter not implemented** |
| 12–13. Identity consistency, isolated entities | Covered at contract level by `tests/test_cic_rec_contracts.py`, on synthetic fixtures |
| 14–15. Benchmark, native QA integration | Not started |

## Original handoff (as received, from the end of §9)

> *(§9, final rules)* Semantic zoom must not imply that aggregated entities share common
> ownership or coordinated operations. Preserve user-selected entities during transitions
> between levels.

### 10. Investigation modes

Provide alternative graph projections over the same underlying data:

1. Corporate genealogy.
2. Puerto Rico operational continuity.
3. Financial intelligence.
4. Government contracting.
5. Ownership and investment.
6. Institutional relationships.
7. Geographic operations.
8. Historical reconstruction.
9. Evidence assurance.
10. Freeform investigation.

Do not duplicate canonical records to implement different visualization modes.

### 11. Temporal intelligence

Implement temporal filtering with: historical snapshot selection; date-range filtering;
timeline scrubbing; acquisition and merger events; corporate renaming; business
divestitures; ownership changes; contract performance periods; facility operational periods;
historical identity preservation.

Distinguish: event date; effective date; publication date; observation date; source dataset
coverage; valid-from and valid-to intervals; unknown temporal boundaries.

Never interpret source dataset coverage as a confirmed operating period.

### 12. Financial intelligence overlays

Allow users to visualize: federal contracts; Puerto Rico government contracts; subcontracts;
grants; obligations; award modifications; ownership interests; corporate acquisitions; joint
ventures; financial flows where direction and amount are supported.

Keep financial measures semantically distinct. Prevent double counting across awards,
transactions, modifications and overlapping datasets. Display raw unreconciled aggregates as
such.

### 13. Evidence inspector

Every material relationship should support inspection of: subject entity; predicate; object
entity; relationship status; temporal validity; evidence strength; source identifier; source
document; record locator; document hash, when available; contradictory evidence;
identity-resolution status; adjudication history; Puerto Rico nexus; operational continuity
classification.

Missing evidence must be visible. The interface must distinguish database-recorded
confirmation from independently revalidated evidence.

### 14. Mermaid interchange

Implement bidirectional Mermaid compatibility.

**Export:** selected entities; selected relationships; complete bounded subgraphs;
individual investigation groups; cross-group interconnections; historical snapshots;
evidence-status styling; stable entity identifiers; human-readable relationship labels.

**Import:** parse supported Mermaid syntax safely; resolve known entity identifiers; detect
potential identity matches; preserve imported relationship assertions; detect duplicate
relationships; detect contradictions; stage unknown entities; stage unsupported
relationships; preview proposed changes; require authorized adjudication before canonical
promotion.

Where Mermaid cannot preserve the complete graph semantics, provide a structured JSON
sidecar. Imported Mermaid content is data, not executable instructions. Do not execute
arbitrary scripts, HTML or external resources embedded in imported content.

### 15. Graph discovery capabilities

Implement or evaluate: one-hop and multi-hop traversal; shortest documented relationship
paths; alternative relationship paths; connected components; cross-group bridge discovery;
shared parent detection; shared contractor detection; shared facility detection; temporal
overlap analysis; relationship-type filtering; evidence-status filtering; duplicate-name
detection; identifier conflict detection; isolated entity discovery.

Algorithmically discovered associations must remain distinct from verified real-world
relationships. Centrality and graph proximity must not be presented as proof of influence,
coordination or operational involvement.

### 16. Performance requirements

The entire 109,305-entity baseline must remain accessible without requiring simultaneous
full-detail rendering.

Implement: indexed graph queries; bounded neighborhood expansion; progressive loading;
viewport culling where supported; layout caching; incremental graph updates; cancellation of
expensive operations; background processing where appropriate; memory-aware graph expansion;
responsive interaction during loading; graceful degradation on large subgraphs.

Benchmark on the actual target Intel Mac. Measure: cold and warm page initialization; entity
search latency; neighborhood query latency; layout computation time; frame pacing; input
latency; memory consumption; CPU and GPU utilization; long-session stability; workspace save
and restoration time.

Establish measured baselines before defining final performance acceptance thresholds.

### 17. Native integration

Inspect the latest MoneySweep application shell and Droplet QA builds.

Preserve: Finder-based application launch; existing startup sequence; existing MoneySweep
visual identity; native window behavior; existing navigation; offline functionality; existing
data and financial intelligence workflows; approved application-wide interaction conventions.

Do not introduce visible Terminal windows, mandatory browser launches or unnecessary external
services. Coordinate with ongoing Droplet development. Detect overlapping work before
modifying shared components.

### 18. Execution vectors (re-sequenced)

The vector list is as received. The REC column is added by this consolidation and places
each addendum vector inside the handoff vector where it has to happen, so that recursion is
part of the contracts and the query foundation and is not retrofitted after the canvas.

| Vector | Scope as received | REC work placed here |
|---|---|---|
| **V00 — Baseline recovery** | Locate canonical MoneySweep repository. Recover exact branch, commit and working-tree state. Inspect existing GUI and data architecture. Locate PR-MIIOC artifacts. Reverify hashes and cardinalities. Inspect concurrent Droplet development. Identify integration boundaries. | — |
| **V01 — Architecture and contracts** | Establish graph schema. Define node and edge contracts. Define evidence and temporal contracts. Define workspace persistence contracts. Define Mermaid interchange contracts. Evaluate rendering engines. Record architectural decisions. | REC 1, 2 and the contract parts of 9, 10, 11 (**drafted by this change**) |
| **V02 — Graph query foundation** | Implement isolated query adapter. Establish required indexes in staging. Implement traversal. Implement search. Implement bounded graph projections. Verify identity preservation. | REC 3, 4, 10, 12, 13 |
| **V03 — Interactive canvas foundation** | Implement full-window workspace. Integrate selected renderer. Implement pan, zoom and selection. Implement expansion and collapse. Implement graph layouts. Implement minimap and navigation. | REC 5, 6, 7, 8 |
| **V04 — Intelligence interaction** | Implement entity inspector. Implement evidence inspector. Implement group filtering. Implement candidate visibility. Implement pathfinding. Implement cross-group discovery. | — |
| **V05 — Temporal and financial intelligence** | Implement temporal reconstruction. Implement financial overlays. Implement operational continuity projections. Verify aggregation semantics. | REC 9 |
| **V06 — Mermaid interoperability** | Implement safe import. Implement export. Implement structured sidecar. Implement identity reconciliation. Verify round-trip fidelity. | REC 11 |
| **V07 — Workspace management** | Implement saved workspaces. Implement annotations. Implement manual layouts. Implement undo and redo. Implement restoration and recovery. | tabs, split canvas, bookmarks, snapshots |
| **V08 — PR-MIIOC integration** | Import or connect the verified corpus in read-only mode. Preserve investigation groups. Preserve candidate relationships. Expose identity conflicts. Expose missing evidence. Verify corpus accessibility. | re-run REC 12, 13 on the real corpus |
| **V09 — Optimization** | Benchmark Intel performance. Optimize query execution. Optimize graph rendering. Optimize layout computations. Verify long-session stability. | REC 14 |
| **V10 — Native QA integration** | Integrate with isolated MoneySweep QA build. Verify existing page functionality. Verify startup compatibility. Verify offline operation. Verify accessibility. Capture screenshots and interaction recordings. | REC 15 |
| **V11 — Release candidate assurance** | Execute positive and negative tests. Execute regression tests. Verify data integrity. Verify reproducibility. Verify rollback. Freeze artifacts and receipts. Prepare independent review. | — |

### 19. Mandatory negative tests

Demonstrate that the system does not:

- Merge entities solely because their names match.
- Infer ownership from a contract.
- Infer operational continuity from an acquisition.
- Promote imported Mermaid assertions automatically.
- Treat shared investors as proof of coordination.
- Convert graph proximity into factual relationships.
- Misrepresent dataset coverage as operational dates.
- Double count financial records.
- Modify the original source corpus.
- Lose user workspace state after interruption.
- Render unbounded graph expansions without safeguards.
- Execute untrusted imported content.
- Require internet connectivity for core functionality.

Covered at contract level by `tests/test_cic_rec_contracts.py`: name-only merge, ownership
recast from a money flow, continuity defaulting to not assessed, coverage as a time basis,
unbounded requests, and active content in Mermaid text. A contract test shows that a
non-conforming document is rejected. It does not show that a running system behaves this
way; the remaining items and the system-level demonstrations belong to V02–V11.

### 20. Deliverables

1. Verified repository baseline.
2. Architecture decision records.
3. Graph data contracts.
4. Rendering engine evaluation.
5. Interactive Canvas implementation.
6. PR-MIIOC investigation workspace.
7. Mermaid import/export implementation.
8. Evidence inspection system.
9. Temporal and financial overlays.
10. Automated test suite.
11. Performance benchmark report.
12. Isolated Intel-compatible native QA build.
13. Screenshots and interaction demonstrations.
14. Reproducibility manifest.
15. SHA-256 artifact manifest.
16. Integration and rollback instructions.
17. Residual findings and unresolved blockers.
18. Next-vector handoff.

Delivered so far: 2 (one ADR) and the REC part of 3. Item 1 is partial.

### 21. Governance and execution constraints

- Source database writes: FALSE.
- Canonical evidence promotion: FALSE without separate authorization.
- Production deployment: FALSE.
- Production branch modification: FALSE.
- Destructive cleanup: FALSE.
- Existing QA build preservation: TRUE.
- Independent application architecture: TRUE.
- Offline capability: TRUE.
- Evidence provenance preservation: TRUE.
- Concurrent development coordination: REQUIRED.
- Certification: WITHHELD pending independent review.

Use an isolated development branch and workspace. Do not overwrite existing Droplet or
MoneySweep deliverables. Do not claim completion, verification or certification without
inspectable evidence. Execute independent ready vectors when other vectors are blocked.
Reopen affected gates when dependencies change.

### 22. Completion criteria

The isolated release candidate is eligible for review when:

- The Canvas page is operational.
- The entire verified corpus is searchable.
- Bounded graph expansion works.
- Investigation groups are navigable.
- Candidate and confirmed relationships remain distinguishable.
- Entity and evidence inspection works.
- Mermaid import/export passes round-trip tests.
- Temporal and financial overlays preserve source semantics.
- Workspace state survives restart.
- Existing MoneySweep functionality passes regression testing.
- Native Intel compatibility is measured.
- Core functionality works offline.
- Source corpus integrity is preserved.
- Build and verification receipts are frozen.

None of these is met.

### 23. Initial execution directive

Begin with V00. Recover the actual repository and development state before selecting
implementation technologies. Proceed automatically through authorized, ready and reversible
vectors. Stop at material blockers, unmet mandatory dependencies or actions requiring
additional authority. Prioritize functional completeness, evidence integrity, native
performance and visual elegance. Do not optimize for superficial feature count.

At every checkpoint, report: verified accomplishments; current branch and commit; files
created or modified; tests executed and results; measured performance; remaining blockers;
decisions requiring approval; next executable vector.

## Open blockers and decisions

| # | Item | Blocks | Needed from |
|---|---|---|---|
| B1 | Handoff §1–§9 not received | Any work that depends on scope, group definitions or visual requirements | Operator |
| B2 | PR-MIIOC corpus and its hashes not located | V00 completion, V08, every corpus-scale claim | Operator |
| B3 | Droplet QA builds and Droplet development state not visible | V00 completion, V10, safe changes to shared components | Operator |
| D1 | `partnerships` has no relationship family in the kernel | One of nine perspectives | Decision on a kernel enum change |
| D2 | Investigation groups are not modelled | Group focus, cross-group perspective at full meaning | Decision: sector, new membership kind, or workspace collection |
| D3 | `feature/network-atlas-bounded-api-v1` overlaps the projection contract | V02 | Decision: supersede, merge first, or retire |
| D4 | Budget ceilings (depth 4, 500 nodes, 2000 edges) are unmeasured placeholders | Freezing the contract | V09 measurements on the target machine |

## Next executable vector

V01, remaining part: rendering engine evaluation, workspace persistence contract, and the
evidence-inspector contract. These do not depend on B1–B3. V02 should not start until D3 is
decided.
