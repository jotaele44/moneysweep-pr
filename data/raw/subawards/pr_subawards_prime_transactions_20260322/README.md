# PR subawards + prime transactions (retrieved 2026-03-22)

USASpending subaward and prime-transaction export scoped to Puerto Rico.

| File | Rows |
| --- | --- |
| `All_Assistance_PrimeTransactions.csv` | 122,272 |
| `All_Contracts_PrimeTransactions.csv` | 56,055 |
| `All_Assistance_Subawards.csv` | 4,895 |
| `All_Contracts_Subawards.csv` | 245 |

The subaward files are the reason this drop exists — prime transactions are
also available from the automated `usaspending_prime` source, but subaward
linkage (prime recipient → subrecipient) is not.

- **Consumer:** none wired yet — the subaward join is performed ad hoc.
- **Caution:** subaward totals must never be added to prime totals; a subaward
  is a portion of its prime award, so summing both double-counts.
- **Provenance:** USASpending Custom Award Data download, retrieved 2026-03-22.
- **Tracking:** CSVs stay OUT of git (205 MB as measured 2026-07-28; matched by
  the `data/**` deny-all, with no allow-list entry). Only this README is
  tracked.

## Notes from an earlier draft

These lines come from an earlier draft of this README that a stash pop committed
alongside the text above (removed 2026-12-08). They are kept as written; they
were not re-checked.

- **Conflicting row counts.** The earlier draft recorded
  `All_Contracts_Subawards.csv` = 102 and `All_Assistance_Subawards.csv` = 632
  rows, against 245 and 4,895 in the table above. The prime-transaction counts
  agree. The CSVs are not in git, so which pair is current is unverified:
  recount before relying on either.
- Scope: place of performance = Puerto Rico (subaward and contract
  prime-transaction place of performance = PR, 100%).
- Built from 10 USASpending Advanced-Search "All Subawards and Prime
  Transactions" bundles exported 2026-03-22, 15:29–16:21. The bundles are
  distinct slices of one query (paginated or split downloads), not duplicates;
  they were combined by row-level union with exact-duplicate removal per file
  type. Subaward data was concentrated in 3 bundles.
- Feeds `usaspending_subawards` / `fsrs_subawards`.
