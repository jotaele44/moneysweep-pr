"""
Download USASpending subawards where place of performance or prime recipient
is in Puerto Rico.

Uses the same spending_by_award endpoint as other downloads but with
subawards=true. Award type codes cover both grants (02-05) and contracts (A-D).

Time windows:
  FY2000-2009, FY2010-2017, FY2018-2022, FY2023-2026

Output:
  data/staging/raw/subawards/subawards_<start>f<end>.csv  (raw per-window)
  data/staging/processed/pr_subawards_master.csv          (deduplicated master)

Usage:
  python3 scripts/download_subawards.py                  # full run
  python3 scripts/download_subawards.py --force          # re-download existing
  python3 scripts/download_subawards.py --fy-start 2017  # only FY2017+
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import requests

from moneysweep.runtime.base_downloader import (
    HttpConfig,
    PageResult,
    build_session,
    http_post_json,
    paginate,
)

from scripts.config import PROJECT_ROOT, setup_logging
from scripts._download_utils import (
    file_has_data as _file_has_data,
    derive_fiscal_year as _derive_fiscal_year,
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

USASPENDING_URL = "https://api.usaspending.gov/api/v2/search/spending_by_award/"

# Must be queried in separate passes — API rejects mixing grant and procurement codes
GRANT_TYPE_CODES = ["02", "03", "04", "05"]
CONTRACT_TYPE_CODES = ["A", "B", "C", "D"]

SUBAWARD_FIELDS = [
    "Sub-Award ID",
    "Sub-Awardee Name",
    "Sub-Award Amount",
    "Sub-Award Date",
    "Prime Award ID",
    "Prime Recipient Name",
    "Awarding Agency",
    "Place of Performance State Code",
    "Description",
]

# Four time windows (calendar start of FY → end of FY)
TIME_WINDOWS: list[dict] = [
    {"label": "2000f2009", "start_date": "2007-10-01", "end_date": "2009-09-30", "fy_start": 2000},
    {"label": "2010f2017", "start_date": "2010-10-01", "end_date": "2017-09-30", "fy_start": 2010},
    {"label": "2018f2022", "start_date": "2018-10-01", "end_date": "2022-09-30", "fy_start": 2018},
    {"label": "2023f2026", "start_date": "2023-10-01", "end_date": "2026-09-30", "fy_start": 2023},
]

MASTER_COLUMNS = [
    "award_id",
    "recipient_name",
    "recipient_uei",
    "awarding_agency",
    "awarding_sub_agency",
    "obligated_amount",
    "award_date",
    "fiscal_year",
    "pop_state",
    "pop_county",
    "description",
    "prime_award_id",
    "prime_recipient_name",
    "prime_award_generated_internal_id",
    "source_file",
    "source_dataset",
    "award_category",
]

MAX_RETRIES = 3
RETRY_BACKOFF = [2, 4, 8]
PAGE_SLEEP = 0.3
RATE_LIMIT_SLEEP = 30
MAX_PAGES = 2000  # safety cap: ~200k records/window before forced stop


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

_HTTP = HttpConfig(
    user_agent="ContractSweeper/1.0",
    max_retries=MAX_RETRIES,
    page_sleep=PAGE_SLEEP,
    rate_limit_sleep=RATE_LIMIT_SLEEP,
)


def _session() -> requests.Session:
    return build_session("ContractSweeper/1.0")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


class _SubawardFetchError(RuntimeError):
    """A USASpending request failed, as opposed to returning no results."""


def _fetch_page(session: requests.Session, payload: dict, logger) -> dict | None:
    return http_post_json(session, USASPENDING_URL, payload, logger=logger, config=_HTTP)


def _paginate(session: requests.Session, base_payload: dict, logger) -> list[dict]:
    """Return every record for ``base_payload``.

    A successful response with no results ends pagination normally. A failed
    request (``_fetch_page`` returns ``None``) raises ``_SubawardFetchError`` on
    any page, so a failure is never mistaken for an empty slice or a short one.
    """

    def _fetch(page):
        payload = {**base_payload, "page": page}
        data = _fetch_page(session, payload, logger)
        if data is None:
            raise _SubawardFetchError(f"request failed on page {page}")
        results = data.get("results", [])
        if not results:
            return PageResult([], None)
        page_meta = data.get("page_metadata", {})
        has_next = page_meta.get("hasNext", page_meta.get("has_next_page", False))
        if page % 10 == 0:
            logger.info(f"    Page {page}")
        return PageResult(results, page + 1 if has_next else None)

    return list(paginate(_fetch, start_marker=1, max_pages=MAX_PAGES))


def _build_payload(window: dict, type_codes: list) -> dict:
    """Build a spending_by_award subawards payload for the given time window and type group."""
    return {
        "filters": {
            "award_type_codes": type_codes,
            "place_of_performance_locations": [{"country": "USA", "state": "PR"}],
            "time_period": [{"start_date": window["start_date"], "end_date": window["end_date"]}],
        },
        "fields": SUBAWARD_FIELDS,
        "page": 1,
        "limit": 100,
        "sort": "Sub-Award Amount",
        "order": "desc",
        "subawards": True,
    }


def _results_to_df(results: list[dict], source_file: str) -> pd.DataFrame:
    """Convert raw API results to a DataFrame with canonical master columns."""
    if not results:
        return pd.DataFrame(columns=MASTER_COLUMNS)

    df = pd.json_normalize(results)

    # Field mapping: API name → master column name
    rename_map = {
        "Sub-Award ID": "award_id",
        "Sub-Awardee Name": "recipient_name",
        "Sub-Award Amount": "obligated_amount",
        "Sub-Award Date": "award_date",
        "Prime Award ID": "prime_award_id",
        "Prime Recipient Name": "prime_recipient_name",
        "Awarding Agency": "awarding_agency",
        "Place of Performance State Code": "pop_state",
        "Description": "description",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # Derive fiscal_year
    if "award_date" in df.columns:
        df["fiscal_year"] = df["award_date"].apply(_derive_fiscal_year)
    else:
        df["fiscal_year"] = ""

    df["source_file"] = source_file
    df["source_dataset"] = "subawards"
    df["award_category"] = "subaward"

    # Ensure all master columns are present
    for col in MASTER_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    return df[MASTER_COLUMNS]


# ---------------------------------------------------------------------------
# Core download logic
# ---------------------------------------------------------------------------


def download_window(
    session: requests.Session,
    window: dict,
    raw_dir: Path,
    force: bool,
    logger,
) -> dict:
    """Download subawards for one time window (two passes: grants then contracts)."""
    label = window["label"]
    stats = {"window": label, "grant_rows": 0, "contract_rows": 0, "errors": [], "warnings": []}

    # (file label, stats key, award type codes). The stats keys must match the
    # "grant_rows"/"contract_rows" that _run() sums into raw_rows.
    for type_group, rows_key, type_codes in [
        ("grants", "grant_rows", GRANT_TYPE_CODES),
        ("contracts", "contract_rows", CONTRACT_TYPE_CODES),
    ]:
        fname = f"subawards_{type_group}_{label}.csv"
        fpath = raw_dir / fname

        if not force and _file_has_data(fpath):
            try:
                existing = pd.read_csv(fpath, dtype=str, low_memory=False)
                rows = len(existing)
            except Exception:
                rows = 0
            logger.info(f"  Skipping {fname} (exists, {rows} rows)")
            stats[rows_key] = rows
            continue

        logger.info(
            f"  Fetching {fname} ({window['start_date']} to {window['end_date']}, type={type_group})"
        )
        payload = _build_payload(window, type_codes)
        try:
            results = _paginate(session, payload, logger)
        except _SubawardFetchError as exc:
            # Leave any earlier raw file in place: it stays authoritative.
            logger.error(f"  Fetch failed for {fname}: {exc}")
            stats["errors"].append(f"{fname}: fetch failed ({exc})")
            continue

        if not results:
            # A successful response with no rows. Expected for the earliest
            # window: USAspending has little subaward data before FFATA
            # reporting began (FY2008-FY2010). Not a failure.
            logger.warning(f"  No results for {fname}")
            stats["warnings"].append(f"{fname}: no results")
            pd.DataFrame(columns=MASTER_COLUMNS).to_csv(fpath, index=False, encoding="utf-8")
            continue

        df = _results_to_df(results, fname)
        raw_dir.mkdir(parents=True, exist_ok=True)
        df.to_csv(fpath, index=False, encoding="utf-8")
        stats[rows_key] = len(df)
        logger.info(f"  Saved {len(df)} rows → {fname}")

    return stats


# ---------------------------------------------------------------------------
# Master build
# ---------------------------------------------------------------------------


def build_master(raw_dir: Path, master_path: Path, logger) -> int:
    """Concatenate all raw subaward CSVs, deduplicate by award_id, write master."""
    files = sorted(raw_dir.glob("subawards_*.csv"))
    if not files:
        logger.warning("  No raw subaward files found — master not written")
        return 0

    frames = []
    for f in files:
        try:
            df = pd.read_csv(f, dtype=str, low_memory=False)
            frames.append(df)
            logger.debug(f"  Loaded {f.name}: {len(df)} rows")
        except Exception as e:
            logger.warning(f"  Skipping {f.name}: {e}")

    if not frames:
        logger.warning("  No data loaded — master not written")
        return 0

    combined = pd.concat(frames, ignore_index=True)
    before = len(combined)
    logger.info(f"  Combined: {before:,} rows before dedup")

    if "award_id" in combined.columns:
        combined = combined.drop_duplicates(subset=["award_id"], keep="first")
        removed = before - len(combined)
        if removed:
            logger.info(f"  Removed {removed:,} duplicate award_id rows")

    master_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(master_path, index=False, encoding="utf-8")
    logger.info(f"  Master written: {len(combined):,} rows → {master_path.name}")
    return len(combined)


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def run(root: Path | None = None) -> dict:
    """Main entry point. Returns summary dict."""
    return _run(root=root, force=False, fy_start=None)


def _run(root: Path | None = None, force: bool = False, fy_start: int | None = None) -> dict:
    """Internal runner used by both run() and main()."""
    if root is None:
        root = PROJECT_ROOT

    raw_dir = root / "data" / "staging" / "raw" / "subawards"
    master_path = root / "data" / "staging" / "processed" / "pr_subawards_master.csv"

    raw_dir.mkdir(parents=True, exist_ok=True)

    logger = setup_logging("download_subawards")
    logger.info("Starting PR subawards download...")

    windows = TIME_WINDOWS
    if fy_start is not None:
        windows = [w for w in TIME_WINDOWS if w["fy_start"] >= fy_start]
        if not windows:
            logger.warning(f"  No time windows with fy_start >= {fy_start}")

    session = _session()
    all_errors = []
    all_warnings = []
    total_rows = 0
    window_stats = []

    for window in windows:
        logger.info(f"[Window {window['label']}] {window['start_date']} to {window['end_date']}")
        try:
            stats = download_window(session, window, raw_dir, force, logger)
        except Exception as e:
            logger.error(f"  Unexpected error on window {window['label']}: {e}")
            stats = {
                "window": window["label"],
                "grant_rows": 0,
                "contract_rows": 0,
                "errors": [str(e)],
                "warnings": [],
            }

        total_rows += stats.get("grant_rows", 0) + stats.get("contract_rows", 0)
        all_errors.extend(stats["errors"])
        all_warnings.extend(stats.get("warnings", []))
        window_stats.append(stats)
        logger.info("")

    session.close()

    logger.info("Building subawards master...")
    master_rows = build_master(raw_dir, master_path, logger)

    summary = {
        "raw_rows": total_rows,
        "master_rows": master_rows,
        "master_path": str(master_path),
        "raw_dir": str(raw_dir),
        "errors": all_errors,
        "warnings": all_warnings,
        "windows": window_stats,
        "status": "OK" if int(master_rows) > 0 else "EMPTY",
    }

    logger.info("=" * 60)
    logger.info("SUBAWARDS DOWNLOAD SUMMARY")
    logger.info("=" * 60)
    logger.info(f"  Raw rows:    {total_rows:,}")
    logger.info(f"  Master rows: {master_rows:,}")
    logger.info(f"  Errors:      {len(all_errors)}")
    logger.info(f"  Warnings:    {len(all_warnings)}")
    for err in all_errors:
        logger.error(f"    {err}")
    for warning in all_warnings:
        logger.warning(f"    {warning}")

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Download USASpending subawards for Puerto Rico")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download existing raw files",
    )
    parser.add_argument(
        "--fy-start",
        type=int,
        metavar="YEAR",
        help="Only download windows with fy_start >= YEAR (e.g. 2017)",
    )
    parser.add_argument(
        "--allow-empty-success",
        action="store_true",
        help="Exit 0 when no rows are returned but outputs are still generated.",
    )
    args = parser.parse_args()

    summary = _run(force=args.force, fy_start=args.fy_start)
    status = str(summary.get("status", "EMPTY"))
    rows_ingested = int(summary.get("master_rows", 0) or 0)
    retry_allowed_empty_success = bool(
        args.allow_empty_success and status == "EMPTY" and rows_ingested == 0
    )
    validation_status = (
        "OK"
        if status == "OK"
        else ("EMPTY_OR_NONFATAL_RETRY" if retry_allowed_empty_success else "EMPTY")
    )

    print("\nSubawards download complete.")
    print(f"  Raw rows:    {summary['raw_rows']:,}")
    print(f"  Master rows: {summary['master_rows']:,}")
    print(f"  Master path: {summary['master_path']}")
    print(f"  Status:      {status}")
    print(f"  retry_allowed_empty_success={str(retry_allowed_empty_success).lower()}")
    print(f"  rows_ingested={rows_ingested}")
    print("  production_inputs_staged=0")
    print(f"  validation_status={validation_status}")
    warnings = summary.get("warnings") or []
    if warnings:
        print(f"  Warnings ({len(warnings)}):")
        for warning in warnings:
            print(f"    {warning}")
    if summary["errors"]:
        print(f"  Errors ({len(summary['errors'])}):")
        for err in summary["errors"]:
            print(f"    {err}")
        if retry_allowed_empty_success:
            return 0
        return 1
    if status == "OK":
        return 0
    if retry_allowed_empty_success:
        return 0
    # Preserve explicit nonzero on EMPTY when allow flag is absent.
    return 1


if __name__ == "__main__":
    sys.exit(main())
