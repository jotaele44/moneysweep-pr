# USASpending prime awards + transactions — PR (consolidated 2026-07-07)

USASpending Advanced Search "Prime Awards, Transactions and Subawards" export,
scoped to place of performance = Puerto Rico (recipients are nationwide:
federal money performed in PR). Part of the `usaspending_fy2026_pr_slice`
dropzone (see `../README.md`).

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

- **Consumer:** none — there is no ingester for the Advanced Search bundle
  format; the files are kept as raw data with provenance.
- **Provenance:** three bundles were uploaded and reduced to one
  (`data/manifests/consolidation/consolidation_manifest.json`, batch
  `2026-07-07_usas_prime_award_bundles`):
  - `…H15M10S11243615.zip` (b3) is byte-identical to `…H15M08S23196692.zip`
    (b2) and was dropped;
  - `…H15M07S06026675.zip` (b1) holds 17 contracts, a strict subset of b2's
    524, and was superseded;
  - the Assistance CSVs were identical across all three;
  - b2 was kept.

  This is a different export type from `../FY2026_All_Contracts_PR.csv`
  (award and transaction detail, not a bulk-archive slice). Record the date
  range and filters used for any re-pull.
- **Tracking:** CSVs stay OUT of git; only this README is tracked.
