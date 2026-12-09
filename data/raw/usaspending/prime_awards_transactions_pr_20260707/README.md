# USASpending prime awards + transactions — PR (retrieved 2026-07-07)

Custom Award Data export from USASpending, scoped to Puerto Rico. Part of the
`usaspending_fy2026_pr_slice` dropzone (see `../README.md`).

| File | Rows |
| --- | --- |
| `Contracts_PrimeTransactions.csv` | 1,692 |
| `Contracts_PrimeAwardSummaries.csv` | 524 |
| `Assistance_PrimeTransactions.csv` | 0 |
| `Assistance_PrimeAwardSummaries.csv` | 0 |

**The two `Assistance_*` files are empty** (header only). That is how they were
delivered — the export returned no assistance rows for the requested scope. Do
not treat the empty files as an ingest failure, and do not infer that PR
received no federal assistance in the period; re-pull with a widened scope if
assistance coverage is needed.

- **Provenance:** USASpending Custom Award Data download, retrieved 2026-07-07.
  Record the date range and filters used for any re-pull.
- **Tracking:** CSVs stay OUT of git; only this README is tracked.

## Notes from an earlier draft

These lines come from an earlier draft of this README that a stash pop committed
alongside the text above (removed 2026-12-08). They are kept as written; they
were not re-checked.

- Export type: USASpending Advanced-Search "Prime Awards, Transactions and
  Subawards", scope place of performance = Puerto Rico (recipients nationwide:
  federal money performed in PR). Consolidated 2026-07-07.
- Three bundles were uploaded and reduced to one: `…H15M10S11243615.zip` (b3)
  was byte-identical to `…H15M08S23196692.zip` (b2) and dropped;
  `…H15M07S06026675.zip` (b1), 17 contracts, was a strict subset of b2's 524
  and superseded. The assistance CSVs were identical across all three. b2 was
  kept.
- A distinct export type from `../FY2026_All_Contracts_PR.csv` (award and
  transaction detail vs. the bulk FY2026 archive slice).
