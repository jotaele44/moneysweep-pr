# Contributing to moneysweep-pr

Thanks for helping improve moneysweep-pr — a pipeline for tracing Puerto Rico
public money across federal and local sources. This guide covers the workflow and
the automated quality gates every change must pass.

## Operating model

The repository runs under **native execution using staged pull requests from a fresh
`main`** (see `STATUS.md`). Practically:

- Branch from the latest `main`; never commit directly to `main`.
- Keep PRs small and single-purpose. Architecturally significant changes are gated
  by maintainer review (see `.github/CODEOWNERS`).
- The live source of truth for operating state is `reports/current_status.json`;
  the repo is currently `NON_PRODUCTION_DIAGNOSTIC` (paused pending source delivery).

## Quick start

```bash
python -m pip install -r requirements-dev.txt   # runtime + lint/type/test tooling
pre-commit install                              # optional but recommended
```

## Quality gates (all blocking in CI)

Run these locally before pushing — CI enforces every one:

| Gate | Command | CI workflow |
|------|---------|-------------|
| Lint | `ruff check .` | `lint.yml` |
| Format | `make format-check` (`make format` to fix): `ruff format --check` on every tracked `.py` file except the ones `FROZEN_RE` in `lint.yml` excludes (the certified leaderboard runtime files, the hub-rendered Grid V2 Cell_Profile files and the hub-rendered merge-integrity checker) | `lint.yml` |
| Types | `python -m mypy` | `mypy.yml` |
| Tests | `pytest -q` | `ci.yml`, `tests.yml` (3.10–3.12) |
| Lockfile | `uv pip compile requirements.in --universal --python-version 3.10 -o requirements.lock` (no diff) | `lockfile.yml` |
| Docs sync | `python3 tools/check_docs_sync.py --base origin/main` | `docs-sync.yml` |
| Merge integrity | `python3 tools/check_merge_integrity.py`: no tracked JSON file that fails to parse, no key written twice in one object, no leftover conflict marker | `merge-integrity.yml` |
| GUI contract binding | `python3 tools/check_gui_contract_binding.py`: `source_commit` in `.federation/gui_backend_contract.json` is `HEAD` or an ancestor of it, and no watched path changed since (`--repin` to fix) | `gui-backend-parity-local.yml` |

Notes:
- Pin parity matters: CI uses the versions in `requirements-dev.txt` (e.g. mypy
  `2.1.0`, ruff `0.15.18`). Use those locally so results match.
- `mypy` checks `moneysweep/` (scripts are followed but not yet reported).
- `ruff format` is the house style; a `.git-blame-ignore-revs` keeps blame readable
  across the one-time reformat.
- The format gate skips two groups of files, listed in `FROZEN_RE` in `lint.yml`. The
  `ruff-format` pre-commit hook excludes the same pattern, and `make format` and
  `make format-check` read it from `lint.yml`. The production-v1 leaderboard runtime
  files under `scripts/` and `server/backend/` are byte-bound into the certified
  package and TheHub's replay receipt, so they change only under a new certified
  revision. `federation/spatial/pr_grid_v2_profiles.py`,
  `federation/spatial/materialize_pr_grid_v2_profiles.py` and
  `tests/test_pr_grid_v2_profiles.py` are rendered from `thehub-pr`
  `federation-templates/spatial/`, so their formatting belongs to the hub template.
  So does `tools/check_merge_integrity.py`, rendered from
  `federation-templates/baseline/`: the hub wraps it to ruff's default 88 columns, which
  `ruff format` at this repository's 100 columns would undo.
  `ruff check .` still lints both groups. A bare `ruff format .` rewrites them, so use
  `make format` instead.
- `docs-sync` fails its job on a violation, but a failing job blocks a merge only
  once `docs-sync` is a required status check on `main` (a repository setting).
  See *Documentation stays true* below.
- The GUI contract binding gate applies the rule by which the federation auditor in
  `thehub-pr` rates this repository BLOCKED (`CONTRACT_SHA_DRIFT`). The audit is
  bound to the commit `.federation/gui_backend_contract.json` names in
  `source_commit`, and that binding breaks when a watched path changes after it. The
  watched paths are the contract's `discovery` roots and files: `server/backend`,
  `moneysweep`, `desktop`, `scripts`, `dashboard/src` and
  `.federation/gui-capabilities.json`. The gate also counts a watched file moved out of
  the watched paths as a change, which the hub auditor does not yet do.
  
  A PR that changes one, Dependabot's included (an npm bump rebuilds
  `desktop/prebuilt-dashboard`), re-pins in a commit of its own:
  1. merge `main` into the branch if it moved;
  2. commit the change;
  3. run `python3 tools/check_gui_contract_binding.py --repin`;
  4. commit `.federation/gui_backend_contract.json` alone. The contract file is not a
     watched path.
  
  On a PR, CI checks the merge commit; it checks the binding only, not the audit's
  verdict. The job also runs on pushes to `main`, so a stale binding there shows up
  after the merge. Like `docs-sync`, it blocks a merge only once it is a required
  status check.
  
  The hub auditor reads only the capability manifests listed in the contract's
  `discovery.existing_gui_capability_manifests`, and does not merge
  `.federation/gui-capabilities.extensions/` itself. List a fragment there if the hub
  should see it.

### Documentation stays true

A document that describes this repo must not contradict it. If your change makes one
untrue, update that document in the same change. This is enforced: the `docs-sync` CI
job, the `docs-sync` pre-commit hook and a Claude Code Stop hook all run
`tools/check_docs_sync.py`, which checks three things.

1. **Co-change.** `.federation/docs-sync.json` declares which docs cover which paths,
   and which kinds of change count (`on`: add, delete and rename, unless the coupling
   also lists modify). Making such a change to a covered path without touching its doc
   fails, unless a commit message or the PR description carries
   `Docs-Impact: none - <reason>` (say why no doc needs to change; ten characters
   minimum, and reviewers will read it).
2. **References.** A change may not leave a Markdown doc (a root `*.md` file or anything
   under `docs/`) pointing at a path that no longer exists. Only references *your
   change* broke count; older ones are not yours to fix here. A deliberate reference (a
   generated file, say) goes in `ignore_refs`, or is waived for that one doc with
   `Docs-Impact: <doc> - <reason>`. Docs elsewhere in the tree are not read.
3. **The manifest itself** must stay valid: no unknown keys, every coupling's doc must
   exist, and its globs must keep matching something. A glob your change adds that
   matches nothing, or whose last match your change removes, fails; one that already
   matched nothing only warns.

Snapshots (dated audits, receipts, ADRs, changelogs) describe a moment rather than the
repo, so they are listed under `exempt_docs` and never forced to change. A change is
judged by the rules it arrived with as well as the ones it edits, so it cannot pass by
deleting its own coupling, flipping `"mode"` to `"report"` or naming its own author in
`exempt_authors` (that list counts only if the base branch already has it; Dependabot
and the federation bot are always skipped). Setting `"mode": "report"` in the manifest
prints the same findings without failing the job; use it only while triaging a new
manifest. A failing job blocks a merge only once `docs-sync` is a required status check
for `main`, which is a repository setting.

`tools/check_docs_sync.py`, `.github/workflows/docs-sync.yml`, `.claude/settings.json`
and `CLAUDE.md` are rendered from templates in `thehub-pr` and must not be
hand-edited: change the template and re-render (`template-drift.yml` fails the
build if they diverge). `.federation/docs-sync.json` is this repo's own.

## Dependencies

Runtime deps are declared in `requirements.in` and compiled to `requirements.lock`
by [`uv`](https://github.com/astral-sh/uv). If you change a dependency, edit
`requirements.in` and regenerate the lock with the command above — the
`lockfile.yml` check fails on drift. Dependabot proposes weekly updates. It
skips the workflows rendered from `thehub-pr` (`codeql.yml`, `docs-sync.yml`,
`gui-capability-parity.yml`, `merge-integrity.yml`, `secret-scan.yml`): their
action pins change only in `thehub-pr/federation-templates/` and arrive here in a
template sync pull request, because a bump in a rendered copy fails
`template-drift.yml`.

## Tests

- Use the markers in `pytest.ini`: `unit`, `integration`, `pipeline_gate`,
  `non_executing`, `external`.
- Reuse the shared fixtures in `tests/conftest.py` (`tmp_project`, `sample_*_csv`).
- Mock the network: adapters accept an injected `session=`, and credentials are read
  from env vars — never hit a live API in tests.

## Commit & PR

- Write clear, imperative commit messages explaining the *why*.
- Open the PR against `main` and fill out the template. Green CI is required.
- By contributing you agree your work is licensed under the repository's
  [MIT License](LICENSE).

See also `docs/BUILD_EXECUTION_SEQUENCE.md` for the active improvement roadmap and
`CODE_OF_CONDUCT.md` for community expectations.
