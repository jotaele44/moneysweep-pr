# Political Finance Flow Graph

## Scope

This subsystem converts FEC Schedule A/B/E and Puerto Rico OCE/CEE records into a canonical, provenance-bearing graph for donor, committee, PAC, Super PAC, independent-expenditure, vendor, awardee, lobbying-client, and downstream-recipient analysis.

## Materialized outputs

All outputs are written below `data/staging/processed/political_finance/`:

- `political_entities.csv`
- `political_transactions.csv`
- `political_recipient_resolution.csv`
- `political_contract_lobbying_correlations.csv`
- `political_flow_paths.csv`
- `political_materialization_accounting.csv`

## Edge contract

`political_transactions.csv` holds two kinds of row: money flows and relationship edges.

### Money flows

Every money flow is built through `MoneyFlowObservation` in
`moneysweep/political_finance/money_flows.py`, from the payer (`source_entity_id`) to the payee
(`target_entity_id`). A flow row leaves `edge_type` empty, because money movement is not a
relationship edge, and fills three columns that relationship edges leave empty:

| Column | Meaning |
|---|---|
| `transaction_type` | The source subtype: `DONATED_TO`, `DISBURSED_TO`, `TRANSFERRED_TO` or `INDEPENDENT_EXPENDITURE` |
| `flow_type` | The canonical concept from the relationship vocabulary crosswalk |
| `flow_amount_state` | Whether the source amount could be carried as an exact amount |

| `transaction_type` | `flow_type` | Meaning |
|---|---|---|
| `DONATED_TO` | `MONEY_CONTRIBUTION` | FEC, OCE, or CEE receipt |
| `DISBURSED_TO` | `MONEY_PAYMENT` | Schedule B downstream outflow |
| `TRANSFERRED_TO` | `MONEY_PAYMENT` | Schedule B committee-to-committee transfer using a known recipient committee ID |
| `INDEPENDENT_EXPENDITURE` | `MONEY_INDEPENDENT_EXPENDITURE` | Schedule E payment from the committee to the vendor it paid |

`flow_amount_state` takes four values:

- `EXACT`: a non-negative decimal. Only this value reaches the observation's `amount`, in `USD`.
- `UNKNOWN`: no amount on the source row.
- `NEGATIVE`: a negative amount, such as a refund or a correction. It is kept as found and not
  reversed.
- `UNPARSEABLE`: text that is not a plain decimal, such as `1,000`.

Every row is kept, with its source amount text in `amount`. Row ids are unchanged from when
these rows were edges. `money_flow_observations()` reads the persisted rows back as
`MoneyFlowObservation` objects.

### Relationship edges

| Edge | Meaning |
|---|---|
| `AUTHORIZED_COMMITTEE_OF` | Principal campaign committee to candidate |
| `AFFILIATED_WITH` | Explicit committee affiliation |
| `ADVOCATES_FOR` | Schedule E: the committee spent to support or oppose the candidate. No amount; `stance` is `SUPPORT`, `OPPOSE` or `UNKNOWN` |

### Independent expenditures

A Schedule E line says a committee paid a vendor to support or oppose a candidate, so it is
split in two (`moneysweep/political_finance/independent_expenditures.py`, shared with
`scripts/build_campaign_finance_entities.py`):

- an `INDEPENDENT_EXPENDITURE` money flow from the committee to the vendor (an
  `ie_payee_...` entity of type `DOWNSTREAM_RECIPIENT`, identified by filed name and state, not
  resolved). It keeps the candidate as `candidate_entity_id` and the `stance`;
- an `ADVOCATES_FOR` link from the committee to the candidate, written for every line.

The candidate is never the payee. A blank or unrecognized indicator is `UNKNOWN`, not support.

These columns are filled on Schedule E rows and empty on others:

| Column | Meaning |
|---|---|
| `stance` | `SUPPORT`, `OPPOSE` or `UNKNOWN`, from `support_oppose_indicator` |
| `candidate_entity_id` | On the flow: the candidate the money was spent for or against |
| `payee_missing` | `true` on a link whose line names no payee, so no flow was written |
| `unattributed_amount_text` | On such a link: the source amount, kept but not attributed to anyone |
| `memo_or_notice` | `true` for a memo line or a 24/48-hour notice, which other lines can repeat |

A CSV downloaded before 2026-12-28 has no payee columns, so each of its lines is a link only
until it is downloaded again. Memo lines and notices are flagged, not removed, so summing every
flow can count the same money twice.

## Resolution and correlation rules

Recipient resolution remains fail-closed. Only a unique exact normalized-name match is accepted automatically. Ambiguous and unmatched recipients remain review-required nodes.

Contract and lobbying correlations are analytical leads, not causal assertions. They require exact normalized-name agreement. When dates exist, the output records the nearest non-negative day interval and applies a 730-day default window. Evidence, method, and confidence are persisted per row.

## Candidate and affiliation input

The materializer consumes `data/staging/processed/pr_fec_candidates.csv` when available. Expected fields are `candidate_id`, `name`, and `principal_campaign_committee_id`. Missing candidate input is recorded as `accounted_zero`; it does not silently imply complete coverage.

## Verification

```bash
python scripts/download_fec_committees.py --force
python scripts/materialize_political_finance_graph.py
python -m pytest tests/test_political_finance_flow_graph.py tests/test_political_finance_completion.py -v
python -m pytest -q
```

The accounting output requires every configured input and output to be either nonzero or explicitly `accounted_zero`. A zero row count remains a coverage gap unless the source is genuinely inapplicable.

## Capability matrix

| Capability | State |
|---|---|
| Schedule A donations | implemented |
| Schedule B disbursements | implemented; live rows source-dependent |
| Schedule E independent expenditures | implemented; live rows source-dependent |
| Candidate authorization edges | implemented when candidate master is present |
| Committee affiliation edges | implemented when affiliation IDs are present |
| Committee transfer edges | implemented when recipient committee IDs are present |
| Award and lobbying correlations | implemented as conservative name/time correlations |
| Provenance, confidence, deduplication | implemented |
| Multi-hop paths | implemented |
| Accounted-zero reporting | implemented |
| Live OCE/CEE acquisition | residual gap |
| Reviewed fuzzy aliases | residual gap |
| API/GUI exposure | residual gap |

## Gap ledger

1. Live FEC Schedule B/E materialization still requires API execution and sufficient quota.
2. The candidate master must be produced by the repository ingestion environment; this PR registers and consumes it but does not embed a second credentialed downloader.
3. OCE and CEE remain operator-delivered sources.
4. Exact-name correlations can miss aliases and legal-name changes; fuzzy resolution remains deferred until a reviewed alias registry exists.
5. API and GUI exposure remain outside this data-contract PR.
