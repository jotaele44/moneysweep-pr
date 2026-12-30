# Changelog

All notable changes to moneysweep-pr are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project aims to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
once it leaves its current `NON_PRODUCTION_DIAGNOSTIC` status.

## Scope note — two independently-versioned contracts

This project has **not** yet cut a tagged software release (the pipeline is paused
pending source delivery). Two machine-readable **contracts** are versioned on their
own tracks and are the things downstream consumers actually pin against. Keep them
separate — they share a constant name only, never a lineage:

| Contract | Version | Source of truth |
|----------|---------|-----------------|
| Federation export (`moneysweep-pr-export`, consumed by `spiderweb-pr` query-hub) | `1.2.0` | `scripts/build_export_package.py:EXPORT_CONTRACT_VERSION` |
| Finance-lane report (`moneysweep_finance_lane_report.json`) | `1.0.0` | `readiness/moneysweep_finance_lane.py:EXPORT_CONTRACT_VERSION` |

A bump to the **federation export** version is what the release-tagging workflow
(`.github/workflows/release-tag.yml`) keys off of — see `docs/federation_readiness.md`
§"Cross-repo release & handshake procedure".

## [Unreleased]

### Added

- **Schedule E downloads keep the payee (vendor) of each independent expenditure.**
  `scripts/download_fec_committees.py` and `scripts/download_fec_schedule_e_resumable.py`
  append 10 columns to `pr_fec_independent_expenditures.csv`, from one shared list
  (`SCHEDULE_E_PAYEE_FIELDS`):
  - the payee's name, city, state and ZIP;
  - `expenditure_description`;
  - the line identifiers `transaction_id`, `sub_id` and `image_number`;
  - `memo_code` and `is_notice`.

  The original 12 columns keep their positions, and no emitter reads the new columns yet;
  they are the input for rebuilding independent expenditures as committee-to-vendor money
  flows. Resumed runs assemble checkpoint pages written before the change. One effect of
  keeping the identifiers: two same-day, same-amount lines are no longer collapsed into one.
- **Recursive Entity Canvas contracts for the Corporate Intelligence Canvas (proposed).**
  Contract definition only: no canvas, query adapter, endpoint or renderer is added, and
  nothing is benchmarked. `docs/adr/ADR_CIC_RECURSIVE_ENTITY_CANVAS.md` records the decision
  that a nested entity canvas is a bounded projection of the canonical registry, addressed by
  canonical identity alone, and never a stored per-entity diagram.
  `docs/CIC_REC_GRAPH_CONTRACT_V1.md` defines the workspace identifier, the projection
  request and response, the navigation state machine, cycle-safe bounded traversal,
  invalidation by corpus revision, temporal and filter inheritance, and the recursive Mermaid
  export with its JSON sidecar. Five schemas are added under `schemas/cic_v1/`, with
  cross-record checks in `moneysweep/validation/cic_rec_contract.py` and synthetic fixtures
  and tests in `tests/`. `docs/CIC_CLAUDE_HANDOFF_CONSOLIDATED.md` joins the handoff
  sections received so far with the REC addendum and lists what is still missing. Existing
  schemas, data, server and dashboard code are unchanged.
- **V2 source discovery for foreign agents and intellectual property.** Three candidates are
  added to the not-yet-registered backlog (`reports/financial_source_coverage_gaps.{csv,md}`):
  the Puerto Rico balance-of-payments IP charges, USPTO patent assignments and the DOJ FARA
  bulk files. They are bound to domains in the coverage report; MS24 gains its first
  candidates. Research only; nothing is registered or ingested. See
  `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md` section 15.
- **V3 relationship vocabulary crosswalk.** `scripts/build_relationship_vocabulary_crosswalk.py`
  inventories every relationship term the repository declares or emits (151 terms in
  8 vocabularies, plus 13 computed emitter sites) and
  checks it against `registries/relationship_vocabulary_crosswalk_v1.yaml`, which maps each term to
  one of 40 canonical concepts. Report: `reports/relationship_vocabulary_crosswalk_v1.md`.
  A map only; no schema or emitter changes. See `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md`
  section 14.
- **V1 real-data validation of the financial-intelligence kernel (MS03).**
  `scripts/validate_financial_intelligence_ms03.py` runs FY2025 USAspending prime contracts and
  subawards for Puerto Rico through the kernel and writes
  `reports/financial_intelligence_ms03_validation_v1.{json,md}`. It found reused subaward ids that
  collapse silently, a place-of-performance gap in flow direction, and two out-of-date USAspending
  adapters. See `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md` section 13.
- **Financial-intelligence decisions (2026-11-30).** Places the five domains the proposal left
  unprioritized (MS04 and MS09 at P1, MS05 and MS20 at P2, MS23 at P3), binds `opm_fedscope` to
  MS04 Public Expenditures, and records why `cms_open_payments` stays out of scope. See
  `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md` sections 4 and 6.
- **Financial and economic intelligence scope v1 (candidate, not adopted).** Adds a 25-domain
  ontology (`registries/financial_intelligence_ontology_v1.json`), an isolated
  `moneysweep.financial_intelligence` kernel (transaction identity with N:N domain projection,
  dated ownership, corporate continuity) and a source-level candidate coverage report. No existing
  stream, schema, identifier, API or view changes; no data is populated; certification is withheld.
  See `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md`.
- **Merge-integrity check.** `merge-integrity.yml` runs `tools/check_merge_integrity.py`
  on every push and pull request. It fails on a tracked JSON file that no longer parses, a key
  written twice in one object, or a leftover conflict marker: what a conflict resolution that
  keeps both sides leaves behind. Both files are rendered from `thehub-pr` (templates at
  `30967c9`), and Dependabot skips the new workflow like the other rendered ones. The two
  duplicate keys it would have flagged were removed first (#771). No Python, dashboard or
  contract file changed.

### Changed

- **Independent expenditures are payments to vendors, plus a stance link to the candidate.**
  `scripts/build_campaign_finance_entities.py` and `moneysweep/political_finance/flow_graph.py`
  split each FEC Schedule E line through the new
  `moneysweep/political_finance/independent_expenditures.py`:
  - a `MONEY_INDEPENDENT_EXPENDITURE` money flow from the committee to the payee (vendor), with
    the candidate kept as `candidate_entity_id`;
  - a non-money `ADVOCATES_FOR` link from the committee to the candidate, with no amount and a
    `stance` of `SUPPORT`, `OPPOSE` or `UNKNOWN`.

  `SUPPORTED`, `OPPOSED`, `INDEPENDENT_EXPENDITURE_FOR` and `INDEPENDENT_EXPENDITURE_AGAINST` are
  no longer written. A blank or unrecognized indicator is now `UNKNOWN`; both emitters used to
  treat it as support. A line with no payee, including every CSV downloaded before 2026-12-28,
  gets the link only, flagged `payee_missing`, with the amount kept as
  `unattributed_amount_text`. Memo lines and 24/48-hour notices are flagged `memo_or_notice`,
  not removed. The crosswalk gains a 42nd concept, `ADVOCATES_FOR`, and four money terms leave
  `write_time_exceptions` (112 terms at 17 sites).

- **NGO name-match asset edges renamed `candidate_executes`; scope §14 step 3 complete.**
  `scripts/ngo_integration.py` wrote a name-and-municipality match (confidence 55) as
  `funded_at`, asserting money moved on the strength of a name match. It now writes
  `candidate_executes`, which the crosswalk maps to `PERFORMS_WORK_ON` (NARROWER); the
  award-id match stays `executes`. This removes the crosswalk's last CONFLICT. The only reader
  (`influence_graph_builder.py`) types every asset edge `executes_project`, so no graph output
  changes; a consumer that filtered `ngo_asset_edges.csv` on `funded_at` must read
  `candidate_executes`. `FUNDED_BY` in `build_edges.py` is recorded as a frozen `canonical_v1`
  exception: a program link with no observed transfer, to be modelled as a flow in canonical_v2.
- **Contract-finance payment edges are flow-marked (scope §14 step 3).**
  `scripts/run_contract_finance_geo_reasoning.py` writes each transaction's recipient-to-agency
  edge with an empty `relationship_type`, `flow_type` `MONEY_PAYMENT` and `transaction_type`
  `received_payment_from`, validated through `MoneyFlowObservation` (agency pays recipient).
  The edge's direction and `amount` are unchanged. `flow_amount_state` comes from the source
  amount, not the coerced float. The edge audit accepts a `flow_type` in place of a
  `relationship_type`, and the QA report adds `flow_marked_edge_count` and
  `flow_amount_states`. Award and `located_in` edges are unchanged. The committed graph outputs
  in `outputs/contract_finance/` were regenerated and their manifest blob SHAs updated. The
  crosswalk drops `code:received_payment_from` and its write-time exception.
- **Influence-graph money edges are flow-marked (scope §14 step 3).**
  `scripts/influence_graph_builder.py` writes `contributes_to`, `funds_asset` and `funds_ngo`
  as money-flow rows in `graphs/entity_edges.csv`: `edge_type` is empty, the term is in
  `transaction_type`, `flow_type` is `MONEY_CONTRIBUTION` or `MONEY_FUNDING`, and
  `flow_amount_state` is read from the source amount text. Each row is validated through
  `MoneyFlowObservation`. Weights are unchanged, so graph metrics and the top-25 ranking do not
  move. The federation `relationships` stream (`scripts/build_export_streams.py`) skips rows
  with a `flow_type` instead of labelling them `related_to`. The schema registry's
  `entity_edges` table gains the three flow columns. The three terms left the crosswalk's code
  vocabulary and write-time exceptions.
- **Campaign-finance contributions are money-flow rows (scope §14 step 3).** The emitter-agnostic
  parts of the pilot (amount states, `amount_state()`, the flow columns and
  `build_observation()`) moved to `moneysweep/entity_network/money_flow_rows.py`;
  `moneysweep/political_finance/money_flows.py` re-exports them unchanged.
  `scripts/build_campaign_finance_entities.py` validates each FEC Schedule A receipt through
  `MoneyFlowObservation` and writes it with `edge_type` empty, `flow_type`
  `MONEY_CONTRIBUTION`, `transaction_type` `CONTRIBUTED_TO` and `flow_amount_state`; ids and
  source amount text are unchanged. Independent-expenditure rows stay edges. The
  campaign-contributions leaderboard reads `transaction_type` (falling back to `edge_type` for
  older files), so its totals do not change. `CONTRIBUTED_TO` left the crosswalk's code
  vocabulary and write-time exceptions.
- **Political-finance money rows are built as `MoneyFlowObservation` (scope §14 step 3,
  pilot).** Receipts, disbursements and committee transfers in `political_transactions.csv`
  now go through `moneysweep/political_finance/money_flows.py`, the class's first emitter and
  reader. Those rows keep their ids and source amount text, leave `edge_type` empty, and gain
  `flow_type` (`MONEY_CONTRIBUTION` or `MONEY_PAYMENT`), `transaction_type` (the source
  subtype) and `flow_amount_state` (`EXACT`, `UNKNOWN`, `NEGATIVE` or `UNPARSEABLE`); only an
  exact amount reaches the observation. Independent expenditures stay edges, because their
  target is the candidate, not a payee. The crosswalk check now treats any money-movement
  concept as non-canonical for a relationship term: the three migrated terms leave the
  write-time exceptions and six `canonical_v1`-spelled money sites (`FUNDED_BY`,
  `COLLECTS_REVENUE`, `ALLOCATES_REVENUE_TO`) join them, 122 in all. See
  `docs/POLITICAL_FINANCE_FLOW_GRAPH.md` and `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md`
  section 14.
- **Write-time relationship vocabulary check.** `scripts/build_relationship_vocabulary_crosswalk.py
  --check` now also fails when a non-canonical relationship term is written at a site the
  registry does not list. A site is an emitting file or a declaring schema or config. The 119
  non-canonical terms already written at 19 sites are recorded in
  `write_time_exceptions` in `registries/relationship_vocabulary_crosswalk_v1.yaml`. The list
  only shrinks: an entry whose emitter migrates is reported stale. No emitter changes. See
  `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md` section 14, step 4.
- **`HOLDS_DEBT` split into holder and issuer.** `scripts/build_edges.py` now writes the 20
  issuer-to-instrument edges from `debt_instruments.csv` as the new `canonical_v1` edge type
  `ISSUES_DEBT`; their edge ids change. `HOLDS_DEBT` keeps only the creditor meaning and nothing
  emits it, since no source records holders. Adds `ISSUES_DEBT` to
  `schemas/canonical_v1/edges.schema.json` (additive enum value) and the crosswalk concept
  `ISSUES_DEBT_INSTRUMENT` (41 concepts). The federation exports still carry these rows as
  `HOLDS_DEBT` until the federation bridge is next run. See
  `docs/FINANCIAL_ECONOMIC_INTELLIGENCE_SCOPE_V1.md` section 14.
- **Canonical relationship vocabulary adopted; operators written as `OPERATES`.** The 40 concepts
  in `registries/relationship_vocabulary_crosswalk_v1.yaml` are now the canonical vocabulary
  (`status: ADOPTED`). `OPERATES` is added to the graph and influence edge schemas.
  `build_influence_edges.py` (was `OWNS_OR_CONTROLS`) and `build_graph_export.py` (was
  `RELATED_TO`) now write the three P3 and concession operator rows as `OPERATES`, from the
  operator to the owner. The regenerated outputs are `data/reference/influence_edges.csv` and
  `exports/graph/{edges,neo4j_edges}.csv`; their edge ids change for those rows.
  `scripts/network_graph.py` (was owner-to-operator `control`) writes them as `operates` from
  operator to owner; `data/staging/processed/graph/` is updated for those 3 edges, its summary
  counts 17 `control` and 3 `operates` edges, and the committed conflict markers in
  `network_summary.json` are resolved. The crosswalk now maps 155 terms with 3 conflicts.
- **V1 decisions applied.** The financial-intelligence kernel refuses every repeated source
  record identity, not only conflicting ones, so distinct rows can no longer collapse silently.
  Flow direction takes place of performance as a tie-breaker and reports `PERFORMED_IN_PR` when
  both parties are outside Puerto Rico but the work is done there.
- **USAspending adapters fixed.** `usaspending_subawards` returned HTTP 422 from the live API; it
  now sends one request per award-type group with `spending_level: "subawards"` and adds an
  `award_type_group` column, `Sub-Recipient UEI` and `Sub-Award Primary Place of Performance`.
  `usaspending_prime` and the grant adapters that share its fields now request `Recipient UEI`,
  which the endpoint fills, and still output it as `recipient_uei`.
- **`MoneyFlowObservation.amount` is an exact decimal string.** It was a `float`, which cannot
  hold cents exactly and disagreed with `financial_classification_v1`. Floats, non-finite values
  and negative amounts are rejected. No code outside the entity-network kernel used the field.
- **Desktop runtime moves to `prii-desktop` 0.3.0, so the Launch Pad is live.**
  The template-drift pin moves from thehub-pr `76d3c08` to `f620d8d` (main,
  after thehub-pr#446 and #451), and the re-render changes four rendered files.
  `requirements-desktop.txt` moves `prii-desktop` from `1313c77` (0.2.0) to
  `dc79dc0` (0.3.0), the first runtime that reads the `LAUNCHPAD` declaration
  already in `desktop/config.py`. The desktop window now opens on the Launch
  Pad (Guest or Operator, starting tab, the Operator-only financial records
  folder, readiness) before MoneySweep starts; see `desktop/README.md`. In a
  Guest session the shared `GuestGuard` answers every `POST`, `PUT`, `PATCH`
  and `DELETE` with 403 (`desktop/config.py` allows none). `--smoke` and `--selftest`
  never show the page, and a start that sets no mode (tests, `--no-window`
  without `--guest`/`--operator`) is unguarded, as before. `codeql.yml` moves
  `github/codeql-action` init/analyze from `cdf488f` to `1bd86f2` (v4.39.4).
  `.github/dependabot.yml` now excludes the four workflows rendered from the
  hub (`codeql.yml`, `docs-sync.yml`, `gui-capability-parity.yml`,
  `secret-scan.yml`) from GitHub Actions updates: their pins move only in the
  hub templates and arrive in a template sync, because a bump in a rendered
  copy fails `template-drift.yml`. No Python, dashboard or contract file
  changed.
- **Frontend dependency gate: one advisory accepted until 2027-02-18, one stale
  entry removed.** `dashboard/audit-allowlist.json` now lists
  GHSA-fc5q-39xc-vjpf (`picomatch`, high, ReDoS through repeated extglobs),
  published while no patched release exists (`<= 4.0.7` is affected and 4.0.7
  is the latest). `picomatch` is installed only through `vite`, `vitest` and
  `tinyglobby`, which use it on this repository's own globs at build and test
  time; nothing from it ships in the dashboard bundle. Without the entry every
  pull request that triggers the desktop build failed the gate. The entry for
  GHSA-g3hv-75wg-m249 (`minimatch`) is removed because `npm audit` no longer
  reports it. No dependency or lockfile changed.
- **GUI capability parity now runs the hub's canonical checker.**
  `scripts/check_gui_parity.py`, `tests/test_gui_parity.py`,
  `docs/GUI_CAPABILITY_PARITY.md` and the `gui-capability-parity.yml` workflow
  are rendered from thehub-pr's templates (template-drift pin moves from
  `d916664` to `76d3c08`). The checker merges the extension fragments itself,
  so the local wrapper `check_gui_parity_with_extensions.py` and the tracked
  `artifacts/gui-capabilities-merged.json` are removed; CI and contributors run
  `python3 scripts/check_gui_parity.py`. The thirteen fragments that lacked an
  `extension_id` now carry one equal to their file name. The manifest names the
  Playwright config that proves capabilities (`discovery.e2e_config`), and
  three end-to-end specs that no workflow ran (`org-change-monitor`,
  `financial-leaderboards`, `ownership-deep-dive`) are now part of
  `npm run test:gui-parity`. The mocked `zip-design.spec.mjs` is no longer
  cited as end-to-end proof for six capabilities; `ownership-deep-dive` now
  cites its own real-backend spec. The parity baseline is unchanged. The README
  banners no longer call the dashboard a diagnostic-only surface (superseded by
  thehub-pr ADR 0014).
- **Shared federation templates brought current with the hub.** The
  template-drift pin moves from thehub-pr `4258c3c` to `d916664`, and the five
  rendered files that had fallen behind are re-rendered: the federation export
  manifest schema (the stream list gains `source_monitors`), the PR grid V2
  Cell_Profile module, its materializer and its tests, and the docs-sync
  checker. The profile module moves from `pr-grid-v2-cell-profile/1.0` to
  `1.2`: it now also admits `ADMINISTRATIVE_SET` and `DERIVED_SET` bindings,
  each only with its required uncertainty class and geometry state and always
  counted as non-exact, and it can build profiles incrementally. The
  template-authority lock and `TERMINAL_READY.txt` carry the new hub commit and
  blob hashes, and `TERMINAL_READY.txt` describes the 1.2 admission policy.
- **Frontend `npm audit` gate now uses an expiring allow-list instead of failing
  on advisories that cannot be fixed.** `desktop-build.yml` runs
  `tools/check_npm_audit.py`, which still fails on any advisory at or above
  `moderate` that is not listed in `dashboard/audit-allowlist.json`, fails on an
  expired or reason-less entry, and fails closed if `npm audit` returns no
  report. Two build-time-only advisories with no usable fix are listed, each
  with a rationale and an expiry of 2027-01-05: `braces` GHSA-vfj7-8cjw-p6xm (no
  patched release) and `postcss-selector-parser` GHSA-rj75-hqrm-r3gf (Tailwind 3
  pins the 6.x line). `source-map-js` is fixed by a lockfile bump to 1.2.2; the
  prebuilt dashboard bundle manifest was regenerated for the new fingerprint.
  This unblocks the packaged-app build and its frozen self-test in CI.
- **`tailwindcss-animate` is now a dashboard `devDependency`.** It is a Tailwind
  plugin that `tailwind.config.js` loads at build time, but listing it under
  `dependencies` made npm count `tailwindcss` and its whole transitive tree
  (including `braces` and `postcss-selector-parser`) as runtime dependencies.
  `npm audit --omit=dev` now audits the 101 runtime packages and finds none
  vulnerable, where before it failed on build-time tooling. The frontend gate is
  unchanged: it still audits the full tree against `dashboard/audit-allowlist.json`.
  `package-lock.json` changes only `"dev": true` flags and the root manifest; the
  prebuilt dashboard manifest was regenerated and the bundle assets are
  byte-identical.
- **Dashboard moves from Tailwind CSS 3 to 4, which empties the npm-audit
  allow-list.** Tailwind 4 runs as a Vite plugin (`@tailwindcss/vite`), so
  `postcss`, `autoprefixer`, `tailwind.config.js` and `postcss.config.js` are
  gone: the design tokens, the files Tailwind scans (the same globs the v3
  config used) and the class-based dark mode now live in `dashboard/src/index.css`,
  and `tailwindcss-animate` is replaced by the CSS-only `tw-animate-css`.
  `vite-plugin-singlefile` is replaced by `dashboard/scripts/inline-single-file.mjs`
  (its `micromatch` → `braces` dependency has no patched release); the offline
  export it writes is byte-identical to the old one, and it has its own unit
  tests. With both gone, `braces` GHSA-vfj7-8cjw-p6xm and `postcss-selector-parser`
  GHSA-rj75-hqrm-r3gf no longer appear. Advisories published while this was in
  review are handled separately: `vite`, `vitest`, `undici` and `zod` are bumped
  within their ranges (lockfile only), and a new `minimatch` advisory,
  GHSA-g3hv-75wg-m249, which no eslint release can take the fix for, is the one
  allow-list entry, expiring 2027-02-02. The prebuilt dashboard bundle was
  rebuilt. Against the Tailwind 3 build, the shipped bundle
  served by the real desktop backend shows no pixel, layout or focus-ring
  difference across all 11 tabs plus hover, sheet, select and keyboard-focus
  states at 1280×800 and 390×844. **Browser floor:** Tailwind 4 needs
  Safari/WebKit 16.4, Chrome 111 or Firefox 128; see "WebView requirements" in
  `desktop/README.md`.

### Fixed
- **Campaign Finance no longer reports a missing contribution total as `$0`.** With no
  campaign-finance dataset materialized (every source absent or empty),
  `/campaign-finance/summary` returned `totalContributionAmount: 0` because
  `sum(s["amount"] or 0 ...)` turned each source's `null` into zero, and the dashboard's
  "Signed amount" tile showed `$0` directly above "No campaign-finance datasets are
  materialized...". The total is now `null` when no contribution source reports an amount
  (a source that reports exactly 0 still gives `0`; sources that report an amount are summed
  as before), the client fallback in `dashboard/src/lib/api.js` is `null`, and the tile
  renders an em dash. `fmtMoney` also renders a blank string, `NaN` or an infinite value as
  an em dash instead of `$0` or `$NaN`. That retires the test that pinned `fmtMoney('')` as
  `$0`: it was a deliberate tripwire for a change in the loader's null handling, and the
  case is unreachable today because `_num` in `server/backend/main.py` returns `None` for a
  blank value. Not changed: an unparseable amount inside a present dataset still counts as
  0 (`_amount()` ends in `fillna(0)`), and a total over some but not all sources still sums
  only the sources that report an amount. The prebuilt dashboard bundle was regenerated
  with `build_prebuilt_dashboard.py --build`.
- **The Tailwind 4 upgrade (#678) no longer changes the dashboard's native form controls
  and table cells.** Tailwind 4's preflight resets `margin` and `padding` on every
  element, which also removed browser defaults that Tailwind 3 left alone: the Data
  Sources file picker's button lost its `1px 6px` padding (the file name sat about 6px
  further left), `<option>` lost its `0 2px 1px` padding, and bare `<td>`/`<th>` lost
  theirs. `dashboard/src/index.css` hands those back with `revert-layer`; measured in
  Chrome 156 against the Tailwind 3 bundle, every value is equal again. The prebuilt
  dashboard bundle was regenerated with `build_prebuilt_dashboard.py --build`.
- **Cleared the checks #656 merged red.** `mypy` (`audit_asg_emergency_identity_coverage`
  narrowed the optional coverage contract), the `ruff` format gate (eight files) and one
  unused import; `registries/coverage_contracts.yaml` now matches its JSON (the 1,431
  denominator was on `usaspending_prime`/`usaspending_subawards` instead of
  `asg_emergency_purchases`) with `reports/completeness_matrix.csv` and
  `reports/source_registry_status.csv` regenerated from their tools; one ASG note phrase
  aligned with the test that asserts it (counts unchanged); and the new ASG scripts are
  classified `internal` in a GUI-parity extension (baseline untouched).
- **Cleared the CI failures that were already red on `main`** (separate from the
  desktop Setup fix): two unused imports (`server/backend/case_manager_api.py`,
  `server/backend/materialization.py`) and five files `ruff format` flagged (the
  byte-bound leaderboard runtime files stay excluded, as in `lint.yml`); the
  `httpx2` dependency that recent Starlette needs for `TestClient`, declared in
  `ci.yml`, `tests.yml` and `requirements-dev.txt` (it made
  `tests/test_hud_drgr_audit_api.py` fail at collection); that test's client
  fixture now connects from loopback, as the hardened local-only guard requires;
  and the committed prebuilt dashboard bundle, regenerated with
  `scripts/build_prebuilt_dashboard.py --build` on Node 22.22.2.
- **Desktop Setup & Diagnostics no longer hangs on "Saving configuration and
  starting the app…".** A backend that failed or was slow to import left the
  setup page frozen with no error. The visible-error screen with **Try Again**
  ships in the shared `prii-desktop` runtime (thehub-pr#335); this repo picks it
  up when the federation template pin in `requirements-desktop.txt` is bumped.
- **Source launches no longer fail while importing the backend.** Every launcher
  runs `python desktop/launch.py`, which put `desktop/` first on `sys.path` so
  `desktop/secrets.py` shadowed the standard-library `secrets` module and
  starlette raised `cannot import name 'token_hex'`; `desktop/launch.py` now
  removes its own directory from `sys.path` (regression test in
  `tests/test_desktop_saved_workspace.py`).
- **The workspace folder chosen in Setup & Diagnostics is now actually used.**
  `desktop/config.py` exports it through `MONEYSWEEP_WORKSPACE_ROOT` and
  re-bootstraps the data tree on Save/Repair (`SETUP_ACTION`), and
  `desktop/launch.py` applies the saved choice before bootstrapping on later
  launches (an explicit `MONEYSWEEP_WORKSPACE_ROOT` still wins). Previously the
  data root stayed in `~/Library/Application Support/PRII-MONEYSWEEP`.

### Added
- **Desktop wrapper first run no longer requires Node.js or a browser-download
  repair ritual.** A prebuilt dashboard is committed at
  `desktop/prebuilt-dashboard/` and copied into `dashboard/dist` by
  `desktop/setup.py`, replacing the `npm ci` + `vite build` that made Node.js a
  hard prerequisite of every fresh checkout. `scripts/build_prebuilt_dashboard.py`
  regenerates it (`make prebuilt-dashboard`), and
  `tests/test_desktop_prebuilt_dashboard.py` fails when dashboard sources change
  without a regeneration — without needing Node on the runner.
- **`desktop/preflight.py`** reports which prerequisite is actually blocking setup
  (checkout integrity, writability, Python version, `venv`, dashboard
  availability, `git`, PyPI/GitHub reachability, free disk) in place of the single
  catch-all "needs internet and Node.js" dialog. Network hosts are probed only
  when package installation still remains.
- **Offline first run** via an operator-supplied wheel cache at
  `desktop/wheelhouse/` (or `$PRII_WHEELHOUSE`), documented in
  `docs/DESKTOP_OFFLINE_BOOTSTRAP.md`.
- **`docs/APPLE_NOTARIZATION_RUNBOOK.md`** — activation steps for the
  already-implemented signing/notarization path in `desktop-build.yml`, and an
  explicit statement of what it does and does not cover.

### Changed
- After a successful run on macOS, `desktop/setup.py` clears
  `com.apple.quarantine` from the repo-root launchers, so later launches
  (including `PRII-MONEYSWEEP.app`) open without a Gatekeeper prompt. Targets are
  enumerated rather than walked recursively, so the multi-hundred-megabyte `data/`
  tree is never traversed. No system-wide assessment policy is touched.
- `README.md` now documents the browser-free install (`git clone` sets no
  quarantine flag) and directs browser-ZIP users to `PRII-MONEYSWEEP.command`
  first, which avoids macOS App Translocation entirely.

- **Government-flow coverage expansion — 25 new sources** (`docs/GOVERNMENT_FLOW_COVERAGE.md`),
  taking the registry from 88 → **113** tracked sources (automatable 57 → **65**,
  queued/excluded 31 → **48**):
  - 8 federal API producers (reusing `moneysweep.runtime.base_downloader`):
    `usaspending_loans` (direct loans/guarantees), `usda_farm_subsidies`
    (FSA/RMA), `hud_cdbg_mit` (CDBG-Mitigation), `federal_audit_clearinghouse`
    (SF-SAC Single Audits), `sam_exclusions` (debarment), `fema_individual_assistance`
    (IHP), `opportunity_zones`, `opm_fedscope` (federal payroll).
  - 17 PR-territorial / federal manual dropzone readers via the new shared
    `moneysweep.runtime.dropzone_ingest` helper: `ocpr_contracts` (the
    canonical PR contract registry), `ddec_incentives`, `crim_property_tax`,
    `ases_plan_vital`, `loteria_pr`, `gaming_commission`, `ports_authority`,
    `act_tolls_concession`, `oatrh_payroll`, `ogpe_permits`, `dtop_vehicle_fees`,
    `tourism_room_tax`, `bde_loans`, `prpha_housing_subsidy`, `doj_settlements`,
    `equitable_sharing`, `irs_ctc_eitc_pr`.
  - New `moneysweep/runtime/dropzone_ingest.py` factors the
    `ingest_oce`/`ingest_donaciones` reader (cache → empty-dropzone →
    case-insensitive ES/EN column mapping → blank-key filter → dedupe) into one
    shared, tested helper.
  - All new sources are `required: false` and ship dry-run (producers degrade to
    a header-only CSV without network/keys); live materialization is deferred and
    documented in the runbook.
- **NGO political-donation coverage build-out** (`docs/NGO_DONATION_COVERAGE.md`):
  - `analyze_political_crossref.build_ngo_donation_crossref` — joins
    `ngos_master.csv` against federal FEC + PR CEE/OCE donation feeds, flags
    501(c)(4)/(5)/(6) as `likely_political`, and emits
    `data/staging/processed/ngos/ngo_political_donations.csv`. Auto-invoked from
    `ngo_integration.py` after `ngos_master.csv` is written. New `--ngo` flag on
    the crossref CLI.
  - New `scripts/download_fec_committees.py` — FEC committee master plus
    Schedule B (disbursements) and Schedule E (independent expenditures) so
    PACs, Super PACs, 527s, and party committees become first-class entities.
    New source `fec_committees` in the registry.
  - New `scripts/ingest_oce.py` — PR Oficina del Contralor Electoral
    dropzone reader writing `pr_oce_donations.csv` aligned column-for-column to
    `pr_donaciones.csv`. New source `contralor_electoral` in the registry
    (distinct from the existing `oficina_contralor` government-audit source).
    New source `ngo_integration_layer` declares the NGO master / funding /
    coverage outputs.
  - 990 political-activity signal: `download_nonprofits.py` now writes
    `lobbying_expenditure`, `political_expenditure`, `schedule_c_filed`, and a
    derived `politically_active` flag.
- Build-execution roadmap hardening (`docs/BUILD_EXECUTION_SEQUENCE.md`, Waves A–M):
  - **Quality-gate spine** (now blocking): `ruff` lint + format, `mypy` (pinned 1.11.2),
    `pytest` with a `--cov-fail-under` floor, and a `requirements.lock` drift check.
  - **Critical-path test coverage** for previously-untested runtime helpers, security-
    sensitive pipeline modules, and query adapters.
  - **Cross-repo contract hardening**: a draft-07 schema for the finance-lane report,
    a federation conformance-fixture freshness guard, and single-source pinning of each
    contract version.
  - **Supply-chain automation**: `dependabot.yml`, a lockfile-drift gate, and a scheduled
    `pip-audit`.
  - **Governance scaffolding**: `LICENSE` (MIT), `CONTRIBUTING.md`, `CODEOWNERS`,
    a PR template, `CODE_OF_CONDUCT.md`, and `SECURITY.md`.
  - **Release & versioning** (this entry): this `CHANGELOG.md`, a release-tagging workflow
    keyed to federation `export_contract_version` bumps, and the cross-repo release/handshake
    procedure in `docs/federation_readiness.md`.

### Changed
- Narrowed an over-broad `except Exception` in `moneysweep/runtime/validation_gates.py`
  to `(OSError, UnicodeDecodeError, csv.Error)` so unrelated bugs are no longer swallowed (#221).
- Retired `docs/CODE_GAP_AND_WORKFLOW_AUDIT.md` (2026-06-08 advisory): all of its findings
  (A1, A2/B5, A3, B1, B2, B3, B4, B6) are resolved or mitigated on `main`. The file now carries
  a deprecation banner and is kept for historical reference only; the authoritative record lives
  here and in `docs/BUILD_EXECUTION_SEQUENCE.md` (Waves A–M) (#260).

### Notes
- Status remains `NON_PRODUCTION_DIAGNOSTIC`; no end-to-end production run is gated on
  this changelog. Entries here track engineering/governance changes to the repository, not
  data outputs.

[Unreleased]: https://github.com/jotaele44/moneysweep-pr/commits/main
