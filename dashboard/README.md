# moneysweep-pr Dashboard

> **This dashboard is this producer's own application.** Every human-facing
> capability of the repository must be usable here and proven by an end-to-end
> test (`thehub-pr/docs/adr/0014-spoke-guis-are-complete-domain-apps.md`, which
> supersedes the earlier "diagnostic-only" framing). The hub app
> (`thehub-pr/server/frontend`) remains the cross-producer surface. The rules
> are in `thehub-pr/docs/FEDERATION_GUI_STANDARD.md`.

Local-only React dashboard for the moneysweep-pr (MoneySweep / Contracts)
module. Same federation frontend process as the others — Vite + React (JSX) +
Tailwind + shadcn/ui + react-query, Auth stripped. Data-table centric
(not geospatial), so no map.

## Run

```bash
# 1. Backend (from repo root) — thin FastAPI over the canonical_v1 CSVs, on :8000
pip install -r server/backend/requirements.txt   # fastapi, uvicorn, pandas
uvicorn server.backend.main:app --reload --port 8000

# 2. Frontend (this dir) on :5173
npm install
npm run dev
```

Open http://localhost:5173. (`VITE_API_BASE` overrides the API base; default
`http://localhost:8000`.)

## Styling

Tailwind CSS 4, through the `@tailwindcss/vite` plugin. There is no
`tailwind.config.js` or PostCSS config: the design tokens (colours, radius,
fonts) and the files Tailwind scans for class names are declared in
`src/index.css`. Browsers need Safari 16.4, Chrome 111 or Firefox 128 or newer;
the desktop app's WebView requirements are in `desktop/README.md`.

`npm run build:export` (`VITE_OFFLINE=1`) writes the single-file offline export.
Its inlining step is `scripts/inline-single-file.mjs`, covered by a unit test.

## What it shows
- **Contracts** — joined awarding/contractor names + municipality, filterable by
  agency; detail sheet per contract. *Award amounts are blank in the frozen
  Tranche A canonical set and render as "—".*
- **Entities** — 30 resolved entities in the current frozen canonical set,
  filter by type + search.
- **Relationships** — the 66 canonical edges as a labelled adjacency list
  (`Commonwealth of Puerto Rico —LOCATED_IN→ San Juan`, …).
- **Municipios** — per-municipality contract counts (recharts) + null-safe totals.
- **Grid Cells** — reads one PR Grid V2 Cell_Profile through the read-only
  `/api/grid/v2` API (`server/backend/grid_v2_api.py`). A Cell_ID is checked
  against the pinned grid before any request. The pinned grid identity, the
  profile's data, coverage and storage states, and the Spiderweb hand-off path
  are shown. `NO_DATA` is never presented as a verified zero, and a fail-closed
  503 is shown with its detail and a Retry. Hidden in the offline export, which
  has no backend.

### Keyboard sorting in Contracts and Entities

Tab to a column's named sort button, then press **Enter** or **Space** to
sort. A second activation of the same column reverses its direction. The active
column's header announces ascending or descending order; the chevron and
keyboard-focus treatment identify the control visually. Clicking a header
still works. On narrow screens the table can scroll horizontally to reach the
remaining columns. Sorting only rearranges the loaded rows: missing amounts
stay missing and no financial measure or entity identity is inferred.

## Backend (`server/backend/main.py`)
Reads `data/canonical_v1/*.csv` with pandas (no legacy-pipeline import). Resolves
agency/contractor via `entities.csv` and municipality via `edges.csv`
(`LOCATED_IN`). Validates CSV headers at startup and fails loud on drift. CORS
allows `:5173`.

## API Keys tab — the one deliberate write path

Every other route here is read-only. `/api-keys` (`server/backend/api_keys.py`) is a single, explicit
exception: it lets an operator set pipeline credentials from the browser
instead of hand-editing `.env`, backed by the same `scripts/manage_api_keys.py`
module `scripts/set_api_key.py` (CLI) uses.

What it does and doesn't do:
- It writes to this machine's local `.env` file only. `.env` stays gitignored
  and local-only, per `docs/SECRET_HANDLING_POLICY.md`.
- The pipeline (`run_all.py`) and this backend are separate process
  lifetimes — this endpoint cannot start, feed, or reach a running pipeline.
  A saved key is picked up automatically the next time the pipeline (or a
  producer script) is manually invoked, because its config loader re-reads
  `.env` from disk on every call.
- `GET /api-keys` and the UI only ever report set/not-set per key — never a
  value, matching the secret-handling policy's audit-output rules.
- Saving a key does **not** itself authorize or unfreeze anything; the
  pipeline's existing preflight and pause-lock gates are unaffected.
- Not covered here: real access control. This assumes the backend only ever
  runs on a trusted local dev machine, same as the rest of this dashboard —
  if it's ever exposed beyond localhost, this endpoint needs auth first.

### Activity timeline keyboard controls

On the Activity tab, the phase buttons expose the selected filter with
`aria-pressed`. The sort button names the next sorting action, and the search
field has an accessible name independent of its placeholder. Phase and sort
controls have a minimum 44px target; keyboard activation preserves the same
filtering and ordering behavior as pointer activation.

### Ownership availability and activity navigation

The ownership issuer menu identifies the issuer without declaring it certified.
The mount status comes from the read-only status endpoint, while certification
scope is displayed only from the successful detail result. A confirmed unmounted
dataset has its own failure message (the backend itself can be online). Retry
refreshes both status and detail without changing records.

Activity links remain internal navigation: malformed values, external/network
paths, backslashes and control characters are rejected before rendering links.
The timeline and upcoming queue support the same canonical dashboard route.
Grid profile and identity Retry reread their existing bound GET queries; a
controlled failure is tested against recovery from the real backend, without
synthesizing a verified zero or geometry.
