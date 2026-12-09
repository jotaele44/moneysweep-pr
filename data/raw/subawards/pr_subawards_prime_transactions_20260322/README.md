# PR subawards + prime transactions (exported 2026-03-22)

USASpending Advanced Search "All Subawards and Prime Transactions" export,
scoped to place of performance = Puerto Rico.

| File | Rows |
| --- | --- |
| `All_Assistance_PrimeTransactions.csv` | 122,272 |
| `All_Contracts_PrimeTransactions.csv` | 56,055 |
| `All_Assistance_Subawards.csv` | see note below |
| `All_Contracts_Subawards.csv` | see note below |

**Unresolved count.** Two earlier versions of this README disagree on the
subaward row counts, and the CSVs are not tracked, so the count cannot be
checked from the repository:

| Source | `All_Contracts_Subawards.csv` | `All_Assistance_Subawards.csv` |
| --- | ---: | ---: |
| Consolidation, 2026-07-07 (`data/manifests/consolidation/consolidation_manifest.json`, batch `2026-07-07_upload_batch_2`) | 102 | 632 |
| Later README text, "measured 2026-07-28" | 245 | 4,895 |

Recount the local files (data rows, excluding the header) and replace this
note with the measured figures and the date measured.

The subaward files are the reason this drop exists — prime transactions are
also available from the automated `usaspending_prime` source, but subaward
linkage (prime recipient → subrecipient) is not. In
`registries/coverage_contracts.yaml` this data corresponds to the
`usaspending_subawards` and `fsrs_subawards` lanes.

- **Consumer:** none wired yet — the subaward join is performed ad hoc.
- **Caution:** subaward totals must never be added to prime totals; a subaward
  is a portion of its prime award, so summing both double-counts.
- **Provenance:** 10 Advanced Search bundles exported 2026-03-22 between 15:29
  and 16:21. They are distinct slices of one query (paginated or split
  downloads), not duplicates: every bundle's prime-transaction CSV differed.
  They were consolidated by a row-level union with exact-duplicate removal per
  file type. Subaward rows were concentrated in 3 of the bundles.
- **Tracking:** CSVs stay OUT of git (205 MB as measured 2026-07-28; matched by
  the `data/**` deny-all, with no allow-list entry). Only this README is
  tracked.
