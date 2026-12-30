# MoneySweep financial and economic intelligence scope v1

**Status:** candidate, not adopted. **Certification:** WITHHELD. **Production adoption:** BLOCKED.
**Baseline:** `main` at `d5a443ef6425d09181f1481d14dd2a5d286dc6af`, audited 2026-11-26.

This document specifies an expansion of MoneySweep from a set of public-money source
lanes into one financial and economic intelligence model for Puerto Rico. It records what
the repository held at the baseline, what this candidate adds, and what stays open.

The candidate adds a classification and conservation layer. It changes no existing
export stream, schema, identifier, API or dashboard view, and it populates no data.

## 1. What the system must be able to answer

1. Who owns Puerto Rico's economic assets?
2. Who finances, operates and controls those assets?
3. Where does capital originate, circulate and ultimately accumulate?
4. Who benefits from government expenditures, contracts, subsidies and incentives?
5. What financial dependencies exist between public, private, domestic and foreign entities?
6. How have these relationships changed historically?

## 2. Baseline audit

Every statement here is read from a committed file at the baseline commit.

| Finding | Evidence |
|---|---|
| The repository is not production-certified: `NON_PRODUCTION_DIAGNOSTIC`. | `STATUS.md`, `federation.json` |
| Three production blockers stand: 3 of at least 8 data layers populated, 18 of at least 100 entities, and fixture data detected. | `data/exports/production_status.json` (2026-07-28) |
| 167 sources are registered. 20 are fully materialized, 3 partially, 144 not. | `reports/source_registry_status.csv` |
| No source has a recorded scheduled success. | `reports/source_freshness.csv`, per `STATUS.md` |
| Identity adjudication already has one engine with fail-closed rules. | `moneysweep/capital_control/resolution_core` |
| Relationships and money movement are already separated by rule. | `moneysweep/entity_network` |
| Amounts already have an exact-decimal, source-bound form. | `moneysweep/financial_classification_v1.py` |
| The legacy flow table uses random `flow_id` values and sums different financial stages. | `docs/FINANCIAL_FLOW_COMPATIBILITY_V1.md` |
| Certified ownership data covers one issuer: Popular, Inc. (BPOP), eight 13F quarters. | `docs/OWNERSHIP_AND_CAPITAL_DEEP_DIVE_V1.md` |
| There is no Foreign Connections module, schema or certified source. | No path under `moneysweep/`, `schemas/` or `registries/` |
| No registered source covers foreign-agent registration (FARA). V2 later found it has no active Puerto Rico nexus in structured fields (section 15). | `registries/source_registry.json` and its extensions |

Two structural observations follow from the audit and shape the design.

**The foundations the proposal asks for at P0 mostly exist.** A unified entity registry,
an evidence contract and a transaction identity were listed as the first priority. The
repository already has the identity engine, the evidence states and the source-bound
amount. What it lacked was a transaction identity that survives being viewed from several
domains, a dated ownership model, and a continuity model. Those three are what this
candidate adds.

**Several vocabularies describe relationships, and nothing reconciled them inside this
repository.** The baseline audit counted five. V3 later measured them properly (section 14):
156 terms in eight vocabularies, plus 13 code sites that set a term from computed values (145
since the step 3 migrations of 2026-12-15 to 2026-12-28). The candidate binds to the kernel and the resolution
core; V3 maps the rest, and section 14 tracks the emitters migrated since.

One inconsistency was found in the reused primitives: `MoneyFlowObservation.amount` in
`moneysweep/entity_network/models.py` was a `float`, while `financial_classification_v1`
rejects floats and carries exact decimal strings. It was left as found at the baseline and
aligned on 2026-11-30: the field is now an exact decimal string and floats are rejected.
No code outside the kernel used the field, so nothing else changed.

## 3. Frozen capabilities

No file that existed at the baseline is modified. Capability parity was checked by running
the existing test suite, the lint and type gates and the GUI parity gate on the candidate
tree (section 9). The candidate's own modules are registered as
`internal` in `.federation/gui-capabilities.extensions/financial-intelligence-v1-internal.json`
because no human-facing workflow reads them. `docs/GUI_CAPABILITY_PARITY.md` describes
fragments by filename pattern and lists none individually, so it is unchanged.

## 4. The ontology

The machine-readable source of truth is `registries/financial_intelligence_ontology_v1.json`,
shaped by `schemas/financial_intelligence_ontology.schema.json` and checked by
`moneysweep.financial_intelligence.ontology.validate_ontology`.

| Element | Count | Notes |
|---|---:|---|
| Domains `MS01`–`MS25` | 25 | Each names the foundations it reuses |
| Foreign Connections relationship classes | 9 | Bound to kernel relationship families; capital relationships bind to money flow |
| Flow kinds | 8 | 3 directions and 5 characters; see below |
| Entity groups | 6 | 36 kinds, each mapped to an existing node kind |
| Continuity dimensions | 7 | Independent of one another |
| Historical periods | 7 | 1898 to present; analytical, not exclusive |
| Analytical capabilities | 20 | Each carries a guardrail |
| Infrastructure classes | 14 | Identity owned outside MoneySweep |
| Source authority ranks | 6 | Ranks 5 and 6 are discovery leads only |
| Scope policies | 10 | As proposed |

The ontology is an overlay. A domain is a view over shared entities, relationships and
transactions; it has no table of its own. That is how one acquisition by a foreign
state-owned enterprise of a Puerto Rico infrastructure operator can appear under Foreign
Connections, Government-Linked Capital, Corporate Ownership, Strategic Infrastructure and
Public-Private Partnerships while remaining one transaction.

### Where the candidate departs from the proposal

These are design decisions made while implementing. Each can be reversed.

1. **The eight flows are two axes, not one list.** Inbound, outbound and internal exclude
   one another and follow from where the two parties are. Pass-through, retained,
   extracted, noncash and contingent describe the kind of movement and can combine with
   any direction, so each needs its own evidence. A noncash outbound asset transfer is
   both. When both parties are outside Puerto Rico but the work is performed there, the
   direction is `PERFORMED_IN_PR` (added after V1, section 13).
2. **Transaction identity is the source-native record, nothing else.** The identity is a
   hash of source, source record and event type. Amount, date, parties, file hash and
   domains are excluded, so a re-retrieved snapshot or a new domain view is the same
   transaction. Two sources reporting the same deal produce two identities until a
   certified equivalence joins them. Matching amounts, dates or names is not an
   equivalence.
3. **Ownership tracing does not report an "ultimate owner".** A chain ends either
   `UNRESOLVED` (unknown holder or uncertified link) or `NO_FURTHER_RECORD` (the corpus
   holds nothing above this holder). Absence from the corpus is not evidence that the
   chain stops there.
4. **Five domains were placed after the proposal.** The proposal's priority table did not
   place Public Expenditures, Public Revenues, US Mainland Connections, Financial Compliance
   or Nonprofit Finance. They were first marked `UNASSIGNED`, then placed on 2026-11-30:
   - MS04 Public Expenditures → P1: the payer side of the government contracts already at P1.
   - MS09 US Mainland Connections → P1: the same jurisdiction test as Foreign Connections;
     without it, external capital that is not foreign has no domain.
   - MS05 Public Revenues → P2: next to Public Debt, which revenue streams are pledged to.
     It needs a revenue measure vocabulary first.
   - MS20 Financial Compliance → P2: it carries the most misuse risk, so it follows the
     identity work.
   - MS23 Nonprofit & Philanthropic Finance → P3: next to grants.

   Political Finance and Lobbying were already in scope and stay `EXISTING_SCOPE`.
5. **"Advanced economic modeling" (P5) has no domain.** It is a capability class, not one
   of the 25.

## 5. The candidate kernel

`moneysweep/financial_intelligence/` holds pure functions over in-memory inputs.

| Module | Provides |
|---|---|
| `transactions.py` | `mstx_` identity, disclosure and valuation gates, domain membership, certified equivalence, unique totals, flow direction and character |
| `ownership.py` | Dated intervals for five interest kinds, share conservation, upward tracing |
| `continuity.py` | Seven-dimension status profile on a date |
| `ontology.py` | Registry loader, structural gates, check that every reused primitive still resolves |
| `coverage.py` | Projection of the registered source denominator onto the 25 domains |

Identity, evidence states and exact-decimal handling are imported from the existing
primitives, not reimplemented.

## 6. Data inventory

`reports/financial_intelligence_domain_coverage_v1.md` projects the 167 registered sources
and 8 known unregistered candidates onto the domains, from the bindings in
`registries/financial_intelligence_source_bindings_v1.json`.

- All 175 are accounted for: 168 bound to at least one domain, 7 explicitly unbound with a reason.
- `opm_fedscope` (federal civilian payroll in Puerto Rico) is bound to MS04 Public Expenditures.
  `cms_open_payments` stays unbound: it is private industry money paid to named physicians,
  which the person-data scope rule restricts.
- 24 of 25 domains have at least one registered source. `MS24` Intellectual Property & Royalties
  has none; V2 found two unregistered candidates for it (section 15).
- 13 domains have no source producing output now.
- Of the six P1 domains, three have no source producing output now: Public Expenditures, US
  Mainland Connections and Government-Linked Capital.

The bindings were assigned from each source's registry identity and family. They say a
source is a candidate input to a domain. They say nothing about its rows, and they are
not coverage.

## 7. Federation boundaries

MoneySweep consumes certified asset identities and geometries from the repository that
owns them. It does not register assets. The ontology names a candidate owner for 5 of the
14 infrastructure classes and leaves 9 unassigned; none is ratified. The proposed
partition is submitted to the hub as `thehub-pr` ADR 0018, which is Proposed, not
Accepted.

Until an owner is ratified for a class, MoneySweep can hold financial relationships about
assets of that class only against source-native identifiers, and cannot claim a federated
asset identity.

## 8. Failure modes

Each guarded failure mode names its test in
`tests/test_financial_intelligence_kernel_v1.py` or
`tests/test_financial_intelligence_ontology_v1.py`.

| ID | Failure | Guard |
|---|---|---|
| FM01 | A transaction in several domains is counted several times | `test_one_transaction_in_five_domains_is_counted_once` |
| FM02 | Identity changes when a snapshot is re-retrieved | `test_identity_ignores_snapshot_amount_and_domains` |
| FM03 | One identity carries conflicting content, or repeats with identical content | `test_conflicting_manifestations_of_one_identity_fail_closed`, `test_an_exact_duplicate_row_is_refused_not_collapsed` |
| FM04 | Two sources are merged because they look alike | `test_only_certified_equivalence_merges_two_sources` |
| FM05 | Certified equivalents disagree on amount | `test_equivalent_transactions_that_disagree_fail_closed` |
| FM06 | An undisclosed amount becomes zero | `test_unknown_amount_stays_unknown_and_records_its_limitation` |
| FM07 | Different currencies or valuation bases are summed | `test_mixed_currency_or_valuation_basis_cannot_be_summed` |
| FM08 | Float, negative or basis-free amounts are accepted | `test_invalid_transactions_are_rejected` |
| FM09 | Guarantees and asset swaps enter a cash total | `test_guarantees_and_asset_swaps_never_enter_a_cash_total` |
| FM10 | Direction is guessed when a party's jurisdiction is unknown | `test_direction_comes_only_from_resolved_jurisdictions` |
| FM27 | Work performed in Puerto Rico by outside parties reads as having no Puerto Rico nexus | `test_place_of_performance_only_refines_no_nexus` |
| FM28 | A new relationship term or computed emitter enters the code unmapped | `test_an_unmapped_code_term_fails_the_check`, `test_an_unaccounted_dynamic_site_fails_the_check` |
| FM11 | A flow is both retained and extracted | `test_retained_and_extracted_on_one_transaction_is_a_conflict` |
| FM12 | An unevidenced domain label is projected | `test_unevidenced_membership_is_not_projected` |
| FM13 | An intermediate or unknown holder is reported as the owner | `test_unknown_or_uncertified_link_ends_the_chain_unresolved` |
| FM14 | A parent company is reported as beneficial owner | `test_a_parent_is_not_a_beneficial_owner` |
| FM15 | An unknown share is treated as zero or one | `test_unknown_share_propagates_as_unknown_not_zero` |
| FM16 | Certified shares exceed 100% | `test_certified_shares_cannot_exceed_the_whole` |
| FM17 | Circular ownership loops or resolves arbitrarily | `test_ownership_gates` |
| FM18 | Ownership is reported for the wrong date | `test_ownership_is_dated` |
| FM19 | An operated asset is read as an operating company | `test_operated_assets_do_not_prove_an_operating_company` |
| FM20 | One of two conflicting statuses is silently chosen | `test_conflicting_certified_statuses_are_kept_as_a_conflict` |
| FM21 | Pre-1898 evidence enters without a justification | `test_pre_1898_evidence_needs_a_justification` |
| FM22 | The ontology drifts from the code it describes | `test_structural_drift_fails_closed`, `test_every_reused_primitive_still_resolves` |
| FM23 | MoneySweep becomes a competing asset registry | `test_moneysweep_owns_no_infrastructure_registry` |
| FM24 | Press or aggregator data establishes a fact | `test_secondary_sources_establish_nothing` |
| FM25 | A source is dropped from, or invented in, the denominator | `test_source_denominator_is_conserved`, `test_phantom_and_contradictory_bindings_fail_closed` |
| FM26 | Adoption is unblocked without certification | `test_candidate_is_not_adopted`, `test_structural_drift_fails_closed` |

### Failure modes with no guard yet

| Failure | Why it is unguarded |
|---|---|
| Nationality or foreign status used as a risk signal | The candidate has no risk classifier to constrain; the rule is policy text only |
| Sensitive personal data admitted to a person record | The candidate defines no person record; the restriction is policy text only |
| A source acquired outside lawful access | Acquisition is out of this candidate's scope |
| Revenue measured with spending vocabulary | `financial_classification_v1` measures cover spending only |
| Amounts compared across decades without a price year | No valuation-date field exists yet |
| Correlation presented as causation in an output | No analytical output exists yet; guardrails are text on each capability |
| Cross-vocabulary edge mismatch | V3 maps every term (section 14), but emitters still write their own spellings; nothing enforces the canonical concept at write time |

## 9. Certification gates

State of each gate on this candidate. "Synthetic" means proven on constructed test inputs
only. "Measured, MS03" means run on one real USAspending snapshot (FY2025, Puerto Rico place of
performance) in V1; see section 13. No other domain has seen real data.

| Gate | State | Basis |
|---|---|---|
| Accuracy | Measured, MS03 only | 4,699 real rows mapped with no rejection; values checked against source bytes by hash, not against an independent total |
| Completeness | OPEN | All 25 domains `DEFINED_NOT_POPULATED`; one has no source |
| Consistency | PASS within the candidate; measured across legacy vocabularies | 148 legacy terms mapped in V3: 0 conflicts (the last fixed 2026-12-22), 4 unmapped, 28 inverse (section 14) |
| Entity identity | Reused unchanged | `resolution_core` |
| Beneficial ownership | Primitive only, synthetic | `ownership.py` |
| Government control | OPEN | `CONTROL` is an interest kind; no public-holder test exists |
| Temporal validity | Primitive only, synthetic | Dated intervals and the 1898 rule |
| Transaction conservation | Measured, MS03: holds; ambiguous rows are refused, not collapsed | 15 grant-subaward rows have no unique source identity and are refused (section 13) |
| Financial reconciliation | OPEN | No reconciliation against a source total |
| Provenance | Partial | Record-level source, record id and byte hash, now recorded for real snapshots; field-level traceability not implemented |
| Failure tests | 28 guarded, 7 unguarded | Section 8. V1 found two failure modes on real data; both are now guarded |
| Existing-capability parity | PASS on this tree | 3,372 existing and new tests pass; the 5 failures in `tests/test_act_acuden_extractor.py` fail identically on the untouched baseline |
| Adoption authorization | Not requested | Blocked until the gates above close |

## 10. What this candidate does not do

- It materializes no data. The V1 validator reads a local, uncommitted snapshot and writes only
  its report.
- It adds no API endpoint, export stream or dashboard view.
- It does not reconcile the legacy flow table or replace any legacy identifier.
- It does not deliver the 20 analytical capabilities. 10 are specified only, 6 are partly
  served by modules that already existed, and 4 have a first primitive here.
- It ratifies no federation ownership boundary.
- It certifies nothing.

## 11. Open decisions

1. Owners for the nine unassigned infrastructure classes. Deferred: a class is assigned when
   a vector needs it, starting with ports and roads.
2. Whether `cms_open_payments` enters scope through a health-sector influence lens.

Decided on 2026-12-01: the 40 V3 concepts are the canonical relationship vocabulary, and the
operator conflicts are fixed (section 14).

Decided on 2026-11-30:
- the five domain priorities (section 4);
- the binding of `opm_fedscope` (section 6);
- exact decimals in `MoneyFlowObservation` (section 2);
- the four decisions V1 raised (section 13): the kernel refuses every repeated source record
  identity, a subaward is identified by prime award, subaward number and subrecipient UEI, flow
  direction uses place of performance as a tie-breaker, and both USAspending adapters are fixed.

## 12. Regenerating

```bash
python -m moneysweep.financial_intelligence.coverage          # rewrite the coverage report
python -m moneysweep.financial_intelligence.coverage --check  # fail if it is stale
python -m pytest tests/test_financial_intelligence_kernel_v1.py tests/test_financial_intelligence_ontology_v1.py --no-cov

# V1 real-data validation (needs network access to api.usaspending.gov)
python scripts/validate_financial_intelligence_ms03.py acquire --fy 2025 --out <dir1>
python scripts/validate_financial_intelligence_ms03.py acquire --fy 2025 --out <dir2>
python scripts/validate_financial_intelligence_ms03.py measure --snapshot <dir1> --snapshot <dir2>
python scripts/validate_financial_intelligence_ms03.py check   # fail if the Markdown is stale

# V3 relationship vocabulary crosswalk
python scripts/build_relationship_vocabulary_crosswalk.py          # rewrite the report
python scripts/build_relationship_vocabulary_crosswalk.py --check  # fail if stale or unmapped
```

## 13. Real-data validation (V1, MS03)

V1 ran USAspending prime contracts, contract subawards and grant subawards with a Puerto Rico
place of performance for federal fiscal year 2025 through the kernel. The full result, with the
SHA-256 of every file measured, is `reports/financial_intelligence_ms03_validation_v1.md`.

The first run changed no kernel behaviour and produced the findings below. You then approved
four decisions, which are now applied, and the report was regenerated from two new retrievals
about six minutes apart. They were byte-identical, so stability over longer gaps
is still unmeasured.

| Source | Rows | Accepted |
|---|---:|---:|
| Prime contracts | 4,438 | 4,438 |
| Contract subawards | 19 | 19 |
| Grant subawards | 242 | 242 |

Findings and their resolution:

1. **Subaward numbers are reused.** Grantees reuse numbers such as `1`: seven numbers cover 71
   grant-subaward rows, one of them 43 different subawards. On the first run, where repeats
   matched on every mapped field, 44 distinct rows collapsed into existing transactions without
   any error.
   - **Resolved, decision 1:** the kernel now refuses every repeated identity, so nothing
     collapses silently (FM03).
   - **Resolved, decision 2:** a subaward is now identified by its prime award, subaward number
     and subrecipient UEI. The endpoint offers no unique row key, so 7 identities still repeat
     across 15 rows, 5 of which are exact duplicate rows. The kernel refuses these 15 as
     ambiguous; they stay unresolved.
2. **Award ID is not an identity.** Three Award IDs are shared by six different awards. Keying on
   `generated_internal_id`, as the kernel does, keeps them apart.
3. **Party-based direction missed Puerto Rico nexus.** 2,485 of 4,438 prime awards, worth
   3,534,354,450.47 USD, are performed in Puerto Rico but paid to recipients located elsewhere,
   and read as `NO_PR_NEXUS`.
   - **Resolved, decision 3:** place of performance is now a tie-breaker, and these awards read
     `PERFORMED_IN_PR` (FM27).
4. **Subaward dollars sit inside prime dollars.** Nine contract subawards (2,837,521.14 USD)
   belong to primes in the same snapshot. The kernel refuses to sum the two sources because
   their valuation bases differ (FM07), which is what prevents the double count.
5. **Both registered USAspending adapters were out of date.** The subaward adapter got HTTP 422
   from the live API, and the prime adapter's `recipient_uei` field was null on every row.
   - **Resolved, decision 4:**
     - `moneysweep/query/adapters/usaspending.py` now sends one subaward request per award-type
       group with `spending_level: "subawards"`, and adds an `award_type_group` column.
     - The prime adapter requests `Recipient UEI` and keeps the `recipient_uei` output column.
     - It still does not request recipient location.
6. **Subaward place of performance is in a different field.** The endpoint leaves
   `Place of Performance State Code` empty for subawards and fills
   `Sub-Award Primary Place of Performance`. All 261 subaward rows have it.
7. **One source feeds two domains.** Contract subawards belong in MS03 and grant subawards in
   MS14 Subsidies & Grants.

The validator is registered as `internal` in
`.federation/gui-capabilities.extensions/financial-intelligence-ms03-validation-v1-internal.json`:
it is a developer harness, and nothing an operator uses reads its output.

## 14. Relationship vocabulary crosswalk (V3)

V3 maps every relationship term the repository declares or emits onto one set of canonical
concepts. It is a map, not a migration: no schema, emitter or export changed.

- The registry is `registries/relationship_vocabulary_crosswalk_v1.yaml`, curated by hand.
- `scripts/build_relationship_vocabulary_crosswalk.py` extracts the terms and writes
  `reports/relationship_vocabulary_crosswalk_v1.md`.
- Its `--check` fails when a term or computed emitter appears that the registry does not account
  for (FM28).

### What was measured

| Vocabulary | Terms |
|---|---:|
| `code` | 43 |
| `config/government_entities/relationship_types.yml` | 25 |
| `_MONEY_FLOW_RELATION_TYPES` in `moneysweep/entity_network/policy.py` | 6 |
| `schemas/canonical_v1/edges.schema.json` | 16 |
| `schemas/entity_parent_map.schema.json` | 4 |
| `schemas/government_entity_relationships.schema.json` | 25 |
| `schemas/graph_edges.schema.json` | 17 |
| `schemas/influence_edges.schema.json` | 12 |

- **Coverage:** all 145 terms are accounted for, none unclassified. V3 measured 156; the step 3
  pilot (below) removed the three political-finance money terms from `code`, the
  campaign-finance migration removed `CONTRIBUTED_TO`, the influence-graph migration
  removed `contributes_to`, `funds_asset` and `funds_ngo`, and the contract-finance
  geo-reasoning migration removed `received_payment_from`. The independent-expenditure
  rebuild (2026-12-28) removed `SUPPORTED`, `OPPOSED`, `INDEPENDENT_EXPENDITURE_FOR` and
  `INDEPENDENT_EXPENDITURE_AGAINST` and added `ADVOCATES_FOR`.
- **Code terms:** the 40 terms under `code` are what Python under `moneysweep/`, `scripts/`
  and `server/` writes into a relationship field. The extractor follows:
  - literals and conditionals;
  - local variables and function parameters;
  - forwarding wrappers;
  - literal loops.
- **Dynamic sites:** 13 sites set a term from data or a computed value.
  The registry names the vocabulary each draws from.
- **Schemas with free-text fields:** `schemas/moneysweep_relationship.schema.json` and
  `schemas/forensics/entity_relationship.schema.json` declare no terms; what fills them comes
  from the emitters above.

Each of the 42 concepts is placed on one entity-network kernel
`RelationshipFamily`, or on `MONEY_FLOW`. Each also states whether it is a producer assertion or
a derived relationship (`prii:AssertedRelationship` or `prii:DerivedRelationship`), following
the hub ontology's relationship family.

### Findings

1. **One meaning, many spellings.** 12 concepts are spelled three or more ways:
   `ACTS_AS_AGENT_FOR` (3), `AFFILIATED_WITH` (3), `AWARDS` (8), `COMPONENT_OF` (3), `HOLDS_ROLE_IN` (4), `LINEAGE_EVENT` (7), `LOBBIES_FOR` (5), `MONEY_PAYMENT` (3), `OPERATES` (5), `OWNS_OR_CONTROLS` (4), `PARENT_OF` (5), `PERFORMS_WORK_ON` (3).
2. **Direction flips.** 28 mappings point the opposite way from their
   concept, for example `SUBSIDIARY_OF` against `PARENT_OF`, or `RECEIVES_CONTRACT` against
   `AWARDS`. A graph that merges vocabularies without the crosswalk would reverse those edges.
3. **No term means two things.** No identical spelling maps to two different concepts. The
   problem is synonyms and direction, not homonyms.
4. **Money movement is written as graph edges.** 21
   terms described money moving, but were used as relationship edges outside
   `MoneyFlowObservation`; 8 remain since the independent-expenditure rebuild (2026-12-28), all
   frozen `canonical_v1` or schema declarations. Examples are `DONATED_TO`,
   `FUNDED_BY` and `COLLECTS_REVENUE`. The kernel's own rule keeps these out of the relationship graph.
5. **Conflicts.** V3 found four conflicting entries covering three problems; none remains.
   - `HOLDS_DEBT` was defined as "holds/issues", which conflates creditor and issuer. It
     appeared twice: in `canonical_v1` and as emitted by code. **Fixed on 2026-12-15** (below).
   - `build_influence_edges.py` wrote P3 and concession operators as `OWNS_OR_CONTROLS`, but
     operating is not owning. **Fixed on 2026-12-01** (below).
   - `funded_at` asserted funding from a name-and-municipality match. **Fixed on 2026-12-22**:
     `ngo_integration.py` now writes `candidate_executes` (`PERFORMS_WORK_ON`, NARROWER), a
     candidate link for review rather than a money term.
6. **Four unmapped.** `BENEFITS_FROM` names no mechanism. `RELATED_TO` and `related_to` are
   catch-alls. `build_graph_export.py` used `RELATED_TO` for P3 and concession operators,
   losing the operating relationship; **fixed on 2026-12-01**, and it now keeps `RELATED_TO`
   only as the fallback for an unrecognised parent-map type.

### Decision (2026-12-01)

The 40 V3 concepts are the canonical relationship vocabulary (41 since 2026-12-15 and 42 since
2026-12-28, below),
and the registry's `status` is `ADOPTED`. The rule: new or changed emitters write a canonical
concept id, keeping the `canonical_v1` spelling where `canonical_v1` already has the concept.
Existing emitters migrate one change at a time, and `--check` fails on any unmapped term.

The case for this rather than any one existing vocabulary: No existing vocabulary covers more than a fraction of the concepts:
`canonical_v1` has 15 terms and no lineage, operating or subaward terms, and the
government-entity set has no money or procurement terms. Where `canonical_v1` already has a
spelling, keep it as the preferred one, because `build_edges.py` already enforces it.

Order of fixes, each its own change:

1. **Done (2026-12-01).** Operators are written as `OPERATES`, from the operator to the owner it
   operates for.
   - The concept is added to `schemas/graph_edges.schema.json` and
     `schemas/influence_edges.schema.json`.
   - `build_influence_edges.py` and `build_graph_export.py` write it for the three operator rows
     in the parent map: LUMA and Genera for PREPA, and Metropistas for the highway authority.
   - The source type stays in `relationship_subtype` or the edge note.
   - `scripts/network_graph.py` writes the same rows as `operates` edges from operator to owner,
     and types the operator nodes `operator_entity` (2026-12-08). All three emitters now agree.
2. **Done (2026-12-15).** `HOLDS_DEBT` is split into holder and issuer.
   - Every `HOLDS_DEBT` edge in the repository was issuer to instrument: `build_edges.py` read
     `issuer_entity_id` from `debt_instruments.csv`. No source records creditors.
   - A 41st concept, `ISSUES_DEBT_INSTRUMENT`, covers the issuer. It is not conduit issuance on
     another body's behalf, which stays `ISSUES_DEBT_FOR`.
   - `canonical_v1` gains the edge type `ISSUES_DEBT`. `build_edges.py` writes it for the same
     20 rows, so their edge ids change. `HOLDS_DEBT` keeps only the creditor meaning and nothing
     emits it.
   - The federation exports still carry the 20 rows as `HOLDS_DEBT` until the federation bridge
     is next run.
3. Move money-movement edges to `MoneyFlowObservation` as each emitter is next touched.
   **Piloted on political finance (2026-12-15).**
   - `moneysweep/political_finance/money_flows.py` builds every receipt (`DONATED_TO`),
     disbursement (`DISBURSED_TO`) and committee transfer (`TRANSFERRED_TO`) row through
     `MoneyFlowObservation`. These are its first emitter and its first reader
     (`money_flow_observations`).
   - The rows stay in `political_transactions.csv` with the same ids. `edge_type` is empty;
     `flow_type` holds the canonical concept (`MONEY_CONTRIBUTION` or `MONEY_PAYMENT`) and
     `transaction_type` the source subtype.
   - `flow_amount_state` is `EXACT`, `UNKNOWN`, `NEGATIVE` or `UNPARSEABLE`. Only an `EXACT`
     amount reaches the observation. Every row and its source amount text are kept, and nothing
     is reversed.
   - Independent expenditures were left as edges at first: their target was the candidate the
     money is spent for or against, and the vendor paid was not on the row. They were rebuilt on
     2026-12-28 (below).
   - **Campaign finance migrated (2026-12-16).** The amount states, `amount_state()`, the flow
     columns and `build_observation()` moved to `moneysweep/entity_network/money_flow_rows.py`,
     shared by every emitter. `scripts/build_campaign_finance_entities.py` writes each FEC
     Schedule A receipt as a flow row (`flow_type` `MONEY_CONTRIBUTION`, `transaction_type`
     `CONTRIBUTED_TO`) in `entity_edges.csv`, with the same id and source amount text. The
     campaign-contributions leaderboard reads `transaction_type` and still accepts the legacy
     `edge_type`.
   - **Influence graph migrated (2026-12-17).** `scripts/influence_graph_builder.py` writes
     FEC contributions (`contributes_to`), bond issuer-to-asset funding (`funds_asset`) and
     funder-to-NGO awards (`funds_ngo`) as flow rows in `graphs/entity_edges.csv`: `edge_type`
     is empty, the term moves to `transaction_type`, and `flow_type` is `MONEY_CONTRIBUTION` or
     `MONEY_FUNDING`. Each row is validated through `MoneyFlowObservation`. The rows stay in the
     graph with the same `weight`, so degree, contract-value weight and the top-25 ranking do
     not move; `funds_asset` still counts as contract value. `flow_amount_state` is read from the
     source amount text, so a weight that the builder coerced (`$1,000`) or defaulted to 1.0 is
     visible as `UNPARSEABLE` or `UNKNOWN`. The `funds_asset` payee is an asset node, not an
     entity. The federation `relationships` export (`scripts/build_export_streams.py`) skips
     any row with a `flow_type` (`money_flow_row`) instead of labelling it `related_to`.
   - **Contract-finance geo-reasoning migrated (2026-12-17).**
     `scripts/run_contract_finance_geo_reasoning.py` writes each transaction's
     recipient-to-agency edge in `entity_graph.graphml` as a flow-marked edge:
     `relationship_type` is empty, `flow_type` is `MONEY_PAYMENT` and `transaction_type` is
     `received_payment_from`. The edge keeps its direction and `amount`; the observation it is
     validated as reads agency (payer) to recipient (payee). `flow_amount_state` is read from
     the source amount, not the coerced float, so a JSON float with no source text is
     `UNPARSEABLE`. The edge audit counts an edge as complete when it has a `relationship_type`
     or a `flow_type`, and the QA report adds `flow_marked_edge_count` and
     `flow_amount_states`. Award (`received_award_from`) and `located_in` edges are unchanged.
     The committed graph outputs in `outputs/contract_finance/` were regenerated from the same
     fixtures and their blob SHAs updated in `artifact_manifest.json`.
   - **NGO asset edges renamed (2026-12-22).** `scripts/ngo_integration.py` wrote a
     name-and-municipality match (confidence 55) as `funded_at`, asserting money from a name
     match. It now writes `candidate_executes`, mapped to `PERFORMS_WORK_ON` as NARROWER: a lead
     for review, not an observed flow or execution. The award-id match stays `executes`. The
     only reader, `influence_graph_builder.py`, maps every `ngo_asset_edges.csv` row to
     `executes_project` regardless of type, so no graph output changes.
   - **`FUNDED_BY` kept as a frozen `canonical_v1` exception (2026-12-22).** `build_edges.py`
     links a project to a funding program from the funding-links seed, with no amount and no
     observed transfer, so there is no `MoneyFlowObservation` to build. It stays in
     `write_time_exceptions`; modelling it as a flow is a canonical_v2 lead.
   - **Independent expenditures migrated (2026-12-28).** Both Schedule E downloaders now keep
     the payee (vendor) and the line identifiers (#803). Both emitters,
     `scripts/build_campaign_finance_entities.py` and
     `moneysweep/political_finance/flow_graph.py`, split each line through
     `moneysweep/political_finance/independent_expenditures.py`:
     - a money flow from the committee to the vendor paid (`flow_type`
       `MONEY_INDEPENDENT_EXPENDITURE`, `transaction_type` `INDEPENDENT_EXPENDITURE`). The
       candidate is kept as context (`candidate_entity_id`, `stance`), not as the payee;
     - a non-money `ADVOCATES_FOR` link from the committee to the candidate, with no amount and a
       `stance` of `SUPPORT`, `OPPOSE` or `UNKNOWN`. A 42nd concept, `ADVOCATES_FOR`
       (GOVERNANCE), covers it. A blank or unrecognized indicator is `UNKNOWN`; before, both
       emitters treated it as support.
     A line with no payee, which includes every CSV downloaded before 2026-12-28, gets the link
     only, with `payee_missing` `true` and the source amount in `unattributed_amount_text`.
     Memo lines and 24/48-hour notices are flagged `memo_or_notice` but not removed, so summing
     every flow can count the same money twice. Payees are identified by filed name and state
     only, with no vendor resolution. `SUPPORTED`, `OPPOSED`, `INDEPENDENT_EXPENDITURE_FOR` and
     `INDEPENDENT_EXPENDITURE_AGAINST` left the code vocabulary and the exception list.
   - **Step 3 is complete.** The money-movement terms still used as edges are the frozen
     `canonical_v1` and schema declarations (`FUNDED_BY`, `DONATED_TO`, `COLLECTS_REVENUE`,
     `ALLOCATES_REVENUE_TO`), each listed as an exception with its reason.
4. Make emitters write canonical concepts, with the crosswalk check extended to enforce it.
   **The check is in place (2026-12-15); the migration is not.**
   - A term is canonical when it is the id of the concept it maps to, in the same direction, or
     an EXACT `canonical_v1` edge type. That second case is why `RECEIVES_CONTRACT` and
     `FUNDED_BY` count, although they point against their concepts.
   - A write site is the file that emits a code term, or the schema or config that declares a
     term.
   - On 2026-12-15, 119 non-canonical terms were written at 19 sites: 43 in 13 code files and 76
     in six declared vocabularies, 50 of them in the government-entity config and schema. They
     are listed in the registry's `write_time_exceptions`. After the step 3 pilot the list holds
     122 terms at 19 sites: 41 in 13 code files and 81 in six declared vocabularies. After the
     campaign-finance migration (2026-12-16) it holds 121 terms at 19 sites: 40 in 13 code files
     and 81 declared. After the influence-graph migration (2026-12-17) it holds 118 terms at 19
     sites: 37 in 13 code files and 81 declared. After the contract-finance geo-reasoning
     migration (2026-12-17) it holds 117 terms at 19 sites: 36 in 13 code files and 81 declared.
     The `funded_at` rename (2026-12-22) swaps one term for another at the same site, so the
     count is unchanged. After the independent-expenditure rebuild (2026-12-28) it holds 112
     terms at 17 sites: 31 in 11 code files and 81 declared.
   - `--check` fails on a non-canonical term at any site not listed. A listed site that stops
     writing its term is reported stale, so the list only shrinks as emitters migrate.
   - The check reads terms statically. A dynamic site is covered only through the vocabulary it
     draws from, and the kernel's blocked money verbs are not write sites.
   - A money-movement (`MONEY_FLOW`) concept is never canonical as a relationship term, so a
     new money edge fails the check at any site. Before the pilot, 6 money-edge sites passed as
     `canonical_v1` spellings (`FUNDED_BY`, `COLLECTS_REVENUE`, `ALLOCATES_REVENUE_TO`); they
     are now exceptions. All 8 money-movement terms still used as edges are exceptions; `funded_at`
     left the money set by rename, and the twelve migrated terms (three political-finance, one
     campaign-finance, three influence-graph, one geo-reasoning, four independent-expenditure)
     left the list.
   - The new `flow_type` and `transaction_type` columns are not inventoried: they are not
     relationship fields.

## 15. Source discovery for foreign agents and intellectual property (V2)

V2 looked for sources for the two gaps the inventory found. It was research only: nothing was
registered or ingested. Each URL was fetched from the buildout environment on 2026-11-30, and
the three candidates are recorded in `reports/financial_source_coverage_gaps.csv`. That file
feeds the audit's not-yet-registered bucket and the domain coverage report.

| Candidate | Domains | Access | What was measured |
|---|---|---|---|
| `pr_bop_ip_charges` | MS24, MS18, MS19 | Planning Board *Balanza de Pagos*, PDF | FY2023 (preliminary) charges for the use of intellectual property: 6,068.5 paid and 76.1 received, USD millions |
| `uspto_patent_assignments` | MS24, MS07 | USPTO economic-research CSV, about 1.8 GB | Schema has an assignee state field; the Puerto Rico row count was not measured |
| `fara_efile_bulk` | MS02, MS08 | DOJ eFile bulk CSV, daily, no key | No active record has a Puerto Rico nexus in structured fields |

### Findings

1. **The largest measured royalty flow leaves Puerto Rico.**
   - The balance of payments reports 6,068.5 million USD paid in FY2023 (preliminary) for the
     use of intellectual property, against 76.1 million received.
   - Payments rose from 1,336.0 million in FY2018 to 6,811.8 million in FY2021.
   - FY2014–2017 print as 0.0, which reads as not measured rather than zero.
   - The figure is a territory-level aggregate with no counterpart or company detail, so it
     supports MS19 Economic Dependencies but cannot name payers or payees.
2. **Patent assignments show ownership transfers, not royalties.** The USPTO dataset records who
   acquires a patent and where the assignee is. It would let MS24 and MS07 trace intellectual
   property owned by Puerto Rico parties. Its Puerto Rico coverage was not measured, and the
   PatentsView API host did not connect from this environment.
3. **FARA has almost no Puerto Rico nexus in structured data.**
   - The structured fields hold 20 historical foreign-principal rows (registered 1943–1985) and
     10 registrants located in Puerto Rico, all terminated. None is active.
   - Six rows list Puerto Rico itself as the "country represented", although Puerto Rico is not
     a foreign country under FARA. This is a data-quality signal, not a finding about foreign
     influence.
   - Current foreign activity on Puerto Rico matters, if any, would appear only in the text of
     filed documents (`FARA_All_RegistrantDocs`).

### What remains open

- `pr_bop_ip_charges` is the only candidate that puts real data into MS24. Registering it
  needs a parser for the PDF tables.
- The USPTO Puerto Rico row count.
- A text search of FARA documents for Puerto Rico activity. This is out of scope until a use
  case needs it.

