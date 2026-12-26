# MoneySweep canonical runtime receipt


The GUI Reachability E2E job also executes `dashboard/tests/runtime-receipt.spec.mjs`
against the actual local backend at 390 and 1440 CSS pixels. It reconciles the
leaderboard's six read routes and financial/identity invariants; exercises the
pinned Grid V2 reference and real unconfigured profile; and checks the root
and unknown-route recovery. MoneySweep does not generate or certify geometry.
The geometry checks establish that the two observed reference-only views and
the fallback do not render a spatial map, not that Spiderweb's geometry is
correct. Only static check IDs and bounded statements are emitted; the receipt
contains no row identities, account values, or source payloads.

The reporter rejects missing, duplicate, malformed, retried, failed, or
wrong-device observations. CI produces the canonical receipt and observation
records alongside the existing browser evidence. A bootstrap run without a
committed receipt does not certify the contract. Bind the unmodified hosted
receipt to its actual tested Git subject; the contract stays OPEN until that
binding and subsequent receipt comparison pass. Once committed, the reporter
compares the new observed check denominator and scope against the receipt.
TheHub additionally checks exact subject ancestry and bound-path drift.

To reproduce the bounded test locally (with the real local backend and
Playwright browser installed):
```sh
cd dashboard
CANONICAL_RUNTIME_RECEIPT=1 npm run test:gui-parity -- runtime-receipt.spec.mjs
```
The local output is diagnostic only. Native packaging, live data acquisition,
full corpus authenticity, and independently certified ownership artifacts are
outside this receipt's scope.
