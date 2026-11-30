"""V1: run real USAspending procurement rows through the financial-intelligence kernel.

Measures what happens when real MS03 Government Procurement data meets the
candidate kernel. It changes no kernel behaviour and writes no canonical data.

    python scripts/validate_financial_intelligence_ms03.py acquire --fy 2025 --out DIR
    python scripts/validate_financial_intelligence_ms03.py measure --snapshot A --snapshot B
    python scripts/validate_financial_intelligence_ms03.py check

`acquire` keeps amounts exactly as the API wrote them (JSON numbers are parsed
as text) and records each file's SHA-256. `measure` writes
reports/financial_intelligence_ms03_validation_v1.{json,md}. `check` fails if
the Markdown no longer matches the JSON. Raw snapshots are not committed; the
report records their hashes so every number can be traced to the bytes measured.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from moneysweep.capital_control.resolution_core import (  # noqa: E402
    CertificationState,
    EvidenceBasis,
)
from moneysweep.financial_intelligence import (  # noqa: E402
    Disclosure,
    DomainMembership,
    FinancialIntelligenceError,
    FlowDirection,
    Transaction,
    domain_rollup,
    geographic_direction,
    make_transaction,
    unique_total,
)

OUT_JSON = REPO_ROOT / "reports" / "financial_intelligence_ms03_validation_v1.json"
OUT_MD = REPO_ROOT / "reports" / "financial_intelligence_ms03_validation_v1.md"
ENDPOINT = "https://api.usaspending.gov/api/v2/search/spending_by_award/"
CONTRACT_CODES = ["A", "B", "C", "D"]
GRANT_CODES = ["02", "03", "04", "05"]
PRIME_FIELDS = [
    "Award ID",
    "Recipient Name",
    "Recipient UEI",
    "Recipient Location",
    "Awarding Agency",
    "awarding_agency_id",
    "Award Amount",
    "Start Date",
    "End Date",
    "Place of Performance State Code",
]
SUB_FIELDS = [
    "Sub-Award ID",
    "Sub-Awardee Name",
    "Sub-Award Amount",
    "Sub-Award Date",
    "Prime Award ID",
    "Prime Recipient Name",
    "Awarding Agency",
    "Place of Performance State Code",
    "Sub-Recipient UEI",
    "Sub-Award Primary Place of Performance",
]
FILES = {
    "prime": "prime_contracts.jsonl",
    "sub_contract": "subawards_contracts.jsonl",
    "sub_grant": "subawards_grants.jsonl",
}
PRIME_BASIS = "award_amount_cumulative_obligation"
SUB_BASIS = "subaward_amount_reported"

SUBAWARD_ADAPTER_FINDING = (
    "usaspending_subawards: the registered adapter mixed contract and grant award type codes and "
    "used a deprecated subaward flag; the live API returned HTTP 422. Fixed alongside V1: one "
    "request per award-type group with spending_level=subawards."
)
PRIME_ADAPTER_FINDING = (
    "usaspending_prime: the registered adapter requested 'recipient_uei', which the endpoint "
    "returns as null on every row. Fixed alongside V1: it requests 'Recipient UEI' and keeps "
    "the 'recipient_uei' output column. It still does not request 'Recipient Location'."
)


def _member(transaction_id: str, domain_id: str, manifestation: str) -> DomainMembership:
    """Award type codes A-D are contracts and 02-05 are grants by the source's definition."""
    return DomainMembership(
        transaction_id,
        domain_id,
        manifestation,
        evidence_basis=EvidenceBasis.AUTHORITATIVE_BINDING,
        state=CertificationState.PASS,
    )


# --- acquisition ---------------------------------------------------------------


def _payload(fy: int, codes: list[str], fields: list[str], page: int, sub: bool) -> dict[str, Any]:
    body: dict[str, Any] = {
        "filters": {
            "award_type_codes": codes,
            "time_period": [{"start_date": f"{fy - 1}-10-01", "end_date": f"{fy}-09-30"}],
            "place_of_performance_locations": [{"country": "USA", "state": "PR"}],
        },
        "fields": fields,
        "page": page,
        "limit": 100,
        "sort": "Sub-Award Amount" if sub else "Award Amount",
        "order": "desc",
    }
    if sub:
        body["spending_level"] = "subawards"
    return body


def _fetch_all(fy: int, codes: list[str], fields: list[str], sub: bool) -> list[dict[str, Any]]:
    import requests

    session = requests.Session()
    session.headers.update({"Accept": "application/json", "User-Agent": "moneysweep-pr-v1/1"})
    rows: list[dict[str, Any]] = []
    for page in range(1, 201):
        response = session.post(ENDPOINT, json=_payload(fy, codes, fields, page, sub), timeout=90)
        response.raise_for_status()
        data = json.loads(response.text, parse_float=str)
        rows.extend(data.get("results") or [])
        if not (data.get("page_metadata") or {}).get("hasNext"):
            return rows
    raise RuntimeError("pagination limit reached; the snapshot would be truncated")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_snapshot(
    out: Path, groups: dict[str, list[dict[str, Any]]], meta: dict[str, Any]
) -> None:
    out.mkdir(parents=True, exist_ok=True)
    files: dict[str, Any] = {}
    for key, rows in groups.items():
        path = out / FILES[key]
        with path.open("w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, sort_keys=True) + "\n")
        files[key] = {"file": FILES[key], "rows": len(rows), "sha256": sha256(path)}
    manifest = {**meta, "files": files}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def acquire(fy: int, out: Path) -> None:
    retrieved = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    groups = {
        "prime": _fetch_all(fy, CONTRACT_CODES, PRIME_FIELDS, sub=False),
        "sub_contract": _fetch_all(fy, CONTRACT_CODES, SUB_FIELDS, sub=True),
        "sub_grant": _fetch_all(fy, GRANT_CODES, SUB_FIELDS, sub=True),
    }
    meta = {"endpoint": ENDPOINT, "fiscal_year": fy, "retrieved_utc": retrieved}
    write_snapshot(out, groups, meta)
    print(f"wrote {out} ({', '.join(f'{k}={len(v)}' for k, v in groups.items())})")


# --- mapping -------------------------------------------------------------------


def load_snapshot(path: Path) -> tuple[dict[str, Any], dict[str, list[dict[str, Any]]]]:
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    groups: dict[str, list[dict[str, Any]]] = {}
    for key, info in manifest["files"].items():
        file_path = path / info["file"]
        if sha256(file_path) != info["sha256"]:
            raise ValueError(f"{file_path}: bytes do not match the recorded SHA-256")
        lines = file_path.read_text(encoding="utf-8").splitlines()
        groups[key] = [json.loads(line) for line in lines if line.strip()]
    return manifest, groups


def jurisdiction(location: Any) -> str | None:
    """PR, US (any other US state or territory), a foreign country code, or None."""
    if not isinstance(location, dict):
        return None
    country = location.get("location_country_code")
    state = location.get("state_code")
    if country == "USA":
        if state == "PR":
            return "PR"
        return "US" if state else None
    return country or None


def _text(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def map_row(kind: str, row: dict[str, Any], sha: str, version: str) -> Transaction:
    if kind == "prime":
        amount = _text(row.get("Award Amount"))
        return make_transaction(
            source_id="usaspending_prime",
            source_record_id=row.get("generated_internal_id") or "",
            event_type="PRIME_AWARD",
            source_sha256=sha,
            source_version=version,
            event_date=_text(row.get("Start Date")),
            origin_ref=f"agency:{row.get('awarding_agency_id')}",
            destination_ref=_text(row.get("Recipient UEI")),
            amount=amount,
            currency="USD" if amount is not None else None,
            valuation_basis=PRIME_BASIS if amount is not None else None,
            disclosure=Disclosure.DISCLOSED if amount is not None else Disclosure.UNKNOWN,
        )
    amount = _text(row.get("Sub-Award Amount"))
    prime_ref = _text(row.get("prime_award_generated_internal_id"))
    return make_transaction(
        source_id="usaspending_subawards",
        source_record_id=_record_id(kind, row),
        event_type="SUBAWARD_CONTRACT" if kind == "sub_contract" else "SUBAWARD_GRANT",
        source_sha256=sha,
        source_version=version,
        event_date=_text(row.get("Sub-Award Date")),
        origin_ref=f"prime:{prime_ref}" if prime_ref else None,
        destination_ref=_text(row.get("Sub-Recipient UEI")),
        amount=amount,
        currency="USD" if amount is not None else None,
        valuation_basis=SUB_BASIS if amount is not None else None,
        disclosure=Disclosure.DISCLOSED if amount is not None else Disclosure.UNKNOWN,
    )


def _record_id(kind: str, row: dict[str, Any]) -> str:
    """Source-native identity of a row.

    Prime awards carry a unique ``generated_internal_id``. A subaward's own
    number is reused by grantees, and the endpoint returns no unique row key, so
    a subaward is identified by its prime award, its subaward number and its
    subrecipient UEI. Amount and date are content, not identity. Rows that are
    still not unique are refused by the kernel as ambiguous.
    """
    if kind == "prime":
        return str(row.get("generated_internal_id") or "")
    parts = (
        _text(row.get("prime_award_generated_internal_id")),
        _text(row.get("Sub-Award ID")),
        _text(row.get("Sub-Recipient UEI")),
    )
    return "|".join(part or "" for part in parts)


# --- measurement ---------------------------------------------------------------


def measure_snapshot(
    manifest: dict[str, Any], groups: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    version = manifest["retrieved_utc"]
    accepted: dict[str, list[Transaction]] = {}
    sources: dict[str, Any] = {}
    for kind, rows in groups.items():
        sha = manifest["files"][kind]["sha256"]
        ok: list[Transaction] = []
        rejected: Counter[str] = Counter()
        for row in rows:
            try:
                ok.append(map_row(kind, row, sha, version))
            except FinancialIntelligenceError as exc:
                rejected[str(exc)] += 1
        ids = Counter(_record_id(kind, row) for row in rows)
        repeated = {i: n for i, n in ids.items() if n > 1}
        by_id: defaultdict[str, set[Transaction]] = defaultdict(set)
        for transaction in ok:
            by_id[transaction.transaction_id].add(transaction)
        amounts = [Decimal(t.amount_decimal) for t in ok if t.amount_decimal is not None]
        distinct_raw = len({json.dumps(r, sort_keys=True) for r in rows})
        info: dict[str, Any] = {
            "rows": len(rows),
            "accepted": len(ok),
            "rejected_by_reason": dict(sorted(rejected.items())),
            "repeated_record_ids": len(repeated),
            "rows_with_repeated_record_id": sum(repeated.values()),
            "max_rows_per_record_id": max(ids.values()) if ids else 0,
            "conflicting_manifestations": sum(1 for v in by_id.values() if len(v) > 1),
            "identical_raw_rows": len(rows) - distinct_raw,
            "unknown_amount": sum(1 for t in ok if t.amount_decimal is None),
            "zero_amount": sum(1 for a in amounts if a == 0),
            "missing_event_date": sum(1 for t in ok if t.event_date is None),
        }
        if kind == "prime":
            award_ids = Counter(str(row.get("Award ID")) for row in rows)
            info["award_id_collisions"] = sum(1 for n in award_ids.values() if n > 1)
            info["rows_sharing_an_award_id"] = sum(n for n in award_ids.values() if n > 1)
            info["missing_recipient_uei"] = sum(
                1 for r in rows if not _text(r.get("Recipient UEI"))
            )
            directions: Counter[str] = Counter()
            performed_amount = Decimal(0)
            for row in rows:
                performance = "PR" if row.get("Place of Performance State Code") == "PR" else None
                direction = geographic_direction(
                    "US", jurisdiction(row.get("Recipient Location")), performance
                )
                directions[direction.value] += 1
                if direction is FlowDirection.PERFORMED_IN_PR and _text(row.get("Award Amount")):
                    performed_amount += Decimal(str(row["Award Amount"]))
            info["direction"] = dict(sorted(directions.items()))
            info["performed_in_pr_amount"] = format(performed_amount, "f")
        else:
            info["missing_prime_reference"] = sum(
                1 for r in rows if not _text(r.get("prime_award_generated_internal_id"))
            )
            numbers = Counter(str(r.get("internal_id") or "") for r in rows)
            info["repeated_subaward_numbers"] = sum(1 for n in numbers.values() if n > 1)
            info["rows_sharing_a_subaward_number"] = sum(n for n in numbers.values() if n > 1)
            info["missing_sub_place_of_performance"] = sum(
                1
                for r in rows
                if jurisdiction(r.get("Sub-Award Primary Place of Performance")) is None
            )
        sources[kind] = info
        accepted[kind] = ok

    prime_ids = {t.source_record_id for t in accepted["prime"]}
    prime_total = unique_total(accepted["prime"])
    sub_contract_total = unique_total(accepted["sub_contract"])
    nested = [
        row
        for row in groups["sub_contract"]
        if _text(row.get("prime_award_generated_internal_id")) in prime_ids
    ]
    nested_amount = sum(
        (Decimal(str(r["Sub-Award Amount"])) for r in nested if _text(r.get("Sub-Award Amount"))),
        Decimal(0),
    )

    memberships = [
        _member(t.transaction_id, "MS03", "usaspending:award_type_contract")
        for t in accepted["prime"] + accepted["sub_contract"]
    ] + [
        _member(t.transaction_id, "MS14", "usaspending:award_type_grant")
        for t in accepted["sub_grant"]
    ]
    everything = accepted["prime"] + accepted["sub_contract"] + accepted["sub_grant"]
    contracts_only = accepted["prime"] + accepted["sub_contract"]
    rollups = {
        "all_sources": _rollup(everything, memberships),
        "prime_and_contract_subawards": _rollup(
            contracts_only, [m for m in memberships if m.domain_id == "MS03"]
        ),
    }

    return {
        "retrieved_utc": manifest["retrieved_utc"],
        "fiscal_year": manifest["fiscal_year"],
        "files": manifest["files"],
        "sources": sources,
        "totals": {
            "prime_contracts": prime_total,
            "contract_subawards": sub_contract_total,
            "contract_subawards_inside_fetched_primes": {
                "rows": len(nested),
                "amount_decimal": format(nested_amount, "f"),
            },
        },
        "domain_split": {
            "MS03": len(accepted["prime"]) + len(accepted["sub_contract"]),
            "MS14": len(accepted["sub_grant"]),
        },
        "rollups": rollups,
    }


def _rollup(transactions: list[Transaction], memberships: list[DomainMembership]) -> dict[str, str]:
    try:
        domain_rollup(transactions, memberships)
    except FinancialIntelligenceError as exc:
        return {"outcome": "FAIL_CLOSED", "reason": str(exc)}
    return {"outcome": "COMPUTED", "reason": ""}


def compare(
    a: dict[str, list[dict[str, Any]]], b: dict[str, list[dict[str, Any]]]
) -> dict[str, Any]:
    """Identity and content stability between two retrievals of the same query."""
    result: dict[str, Any] = {}
    for kind in FILES:
        left = {_record_id(kind, r): r for r in a.get(kind, [])}
        right = {_record_id(kind, r): r for r in b.get(kind, [])}
        both = set(left) & set(right)
        amount_key = "Award Amount" if kind == "prime" else "Sub-Award Amount"
        result[kind] = {
            "only_in_first": len(set(left) - set(right)),
            "only_in_second": len(set(right) - set(left)),
            "in_both": len(both),
            "amount_changed": sum(
                1 for i in both if str(left[i].get(amount_key)) != str(right[i].get(amount_key))
            ),
            "any_field_changed": sum(1 for i in both if left[i] != right[i]),
        }
    return result


def observed_failure_modes(
    first: dict[str, Any], stability: dict[str, Any]
) -> list[dict[str, Any]]:
    src = first["sources"]
    prime = src["prime"]
    rejected = sum(sum(s["rejected_by_reason"].values()) for s in src.values())
    unknown = sum(s["unknown_amount"] for s in src.values())
    drift = sum(s["any_field_changed"] for s in stability.values())
    ambiguous = sum(s["rows_with_repeated_record_id"] for s in src.values())
    rows = [
        (
            "FM02",
            "Identity changes when a snapshot is re-retrieved",
            False,
            f"{sum(s['in_both'] for s in stability.values())} records in both retrievals kept their "
            f"identity; {drift} of them changed content",
        ),
        (
            "FM03",
            "One identity carries conflicting content",
            any(s["conflicting_manifestations"] for s in src.values()),
            f"{src['sub_grant']['repeated_record_ids']} grant-subaward identities still repeat "
            f"across {src['sub_grant']['rows_with_repeated_record_id']} rows; "
            f"{sum(s['conflicting_manifestations'] for s in src.values())} of them carry "
            "conflicting content",
        ),
        (
            "FM04",
            "Two sources are merged because they look alike",
            prime["award_id_collisions"] > 0,
            f"{prime['award_id_collisions']} Award IDs shared by {prime['rows_sharing_an_award_id']} "
            "distinct awards; keying on Award ID would merge them",
        ),
        (
            "FM06",
            "An undisclosed amount becomes zero",
            unknown > 0,
            f"{unknown} rows with no amount kept as unknown",
        ),
        (
            "FM07",
            "Different currencies or valuation bases are summed",
            "cannot be summed" in first["rollups"]["prime_and_contract_subawards"]["reason"],
            "MS03 rollup over primes and contract subawards refused: "
            + (first["rollups"]["prime_and_contract_subawards"]["reason"] or "computed"),
        ),
        (
            "FM08",
            "Float, negative or basis-free amounts are accepted",
            rejected > 0,
            f"{rejected} rows rejected",
        ),
        (
            "FM10",
            "Direction is guessed when a party's jurisdiction is unknown",
            prime["direction"].get("UNRESOLVED", 0) > 0,
            f"{prime['direction'].get('UNRESOLVED', 0)} prime rows unresolved",
        ),
        (
            "NEW03",
            "Distinct source rows silently collapse into one transaction",
            ambiguous > 0 and first["rollups"]["all_sources"]["outcome"] == "COMPUTED",
            f"{ambiguous} rows have an ambiguous identity; the kernel refused them "
            f"({first['rollups']['all_sources']['reason'] or 'no refusal needed'})",
        ),
        (
            "NEW01",
            "Place-of-performance nexus is invisible to party-based direction",
            prime["direction"].get("NO_PR_NEXUS", 0) > 0,
            f"{prime['direction'].get('PERFORMED_IN_PR', 0)} awards performed in Puerto Rico by "
            f"recipients located elsewhere read as PERFORMED_IN_PR "
            f"({prime['performed_in_pr_amount']} USD); "
            f"{prime['direction'].get('NO_PR_NEXUS', 0)} read as NO_PR_NEXUS",
        ),
        (
            "NEW02",
            "Subaward dollars are counted again on top of their prime",
            first["totals"]["contract_subawards_inside_fetched_primes"]["rows"] > 0,
            "subawards whose prime is in the same snapshot",
        ),
    ]
    return [
        {"id": i, "failure": name, "observed": bool(seen), "evidence": note}
        for i, name, seen, note in rows
    ]


def build_report(snapshots: list[Path]) -> dict[str, Any]:
    loaded = [load_snapshot(path) for path in snapshots]
    measured = [measure_snapshot(m, g) for m, g in loaded]
    stability = compare(loaded[0][1], loaded[-1][1])
    return {
        "schema_version": "financial_intelligence_ms03_validation_v1",
        "domain": "MS03",
        "scope": "USAspending prime contracts and subawards with Puerto Rico place of performance, "
        f"federal fiscal year {measured[0]['fiscal_year']}",
        "certification": "WITHHELD",
        "snapshots": measured,
        "stability_first_to_last": stability,
        "failure_modes": observed_failure_modes(measured[0], stability),
        "adapter_findings": [SUBAWARD_ADAPTER_FINDING, PRIME_ADAPTER_FINDING],
    }


# --- rendering -----------------------------------------------------------------


def _total(t: dict[str, Any]) -> str:
    return f"{t['amount_decimal']} {t['currency'] or ''} over {t['counted']} awards".strip()


def render_markdown(report: dict[str, Any]) -> str:
    first = report["snapshots"][0]
    lines = [
        "# MS03 real-data validation v1",
        "",
        "_Generated by `scripts/validate_financial_intelligence_ms03.py measure`. Do not hand-edit._",
        "",
        f"Scope: {report['scope']}. Certification: {report['certification']}.",
        "",
        "## Snapshots",
        "",
        "| Retrieved (UTC) | File | Rows | SHA-256 |",
        "|---|---|---:|---|",
    ]
    for snap in report["snapshots"]:
        for info in snap["files"].values():
            lines.append(
                f"| {snap['retrieved_utc']} | `{info['file']}` | {info['rows']} | `{info['sha256']}` |"
            )
    lines += ["", "## First snapshot through the kernel", ""]
    lines += [
        "| Source | Rows | Accepted | Rejected | Unknown amount | Zero amount |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for kind, s in first["sources"].items():
        rejected = sum(s["rejected_by_reason"].values())
        lines.append(
            f"| {kind} | {s['rows']} | {s['accepted']} | {rejected} | {s['unknown_amount']} | {s['zero_amount']} |"
        )
    prime = first["sources"]["prime"]
    totals = first["totals"]
    nested = totals["contract_subawards_inside_fetched_primes"]
    lines += [
        "",
        f"- Prime contracts: {_total(totals['prime_contracts'])}.",
        f"- Contract subawards: {_total(totals['contract_subawards'])}.",
        f"- {nested['rows']} contract subawards ({nested['amount_decimal']} USD) sit inside primes "
        "in the same snapshot. Adding them to the prime total would count that money twice.",
        f"- Award ID is not unique: {prime['award_id_collisions']} Award IDs are shared by "
        f"{prime['rows_sharing_an_award_id']} distinct awards. The kernel keys on "
        "`generated_internal_id`, which is unique.",
        f"- Recipient UEI missing on {prime['missing_recipient_uei']} prime rows.",
        "- Subaward rows without a place of performance in "
        "`Sub-Award Primary Place of Performance`: "
        f"{first['sources']['sub_contract']['missing_sub_place_of_performance']} of "
        f"{first['sources']['sub_contract']['rows']} contract and "
        f"{first['sources']['sub_grant']['missing_sub_place_of_performance']} of "
        f"{first['sources']['sub_grant']['rows']} grant subawards.",
        f"- Domain split: {first['domain_split']['MS03']} rows to MS03, "
        f"{first['domain_split']['MS14']} grant subawards to MS14. The subaward source feeds two domains.",
        "- Subaward numbers are reused: "
        f"{first['sources']['sub_grant']['repeated_subaward_numbers']} grant-subaward numbers are "
        f"shared by {first['sources']['sub_grant']['rows_sharing_a_subaward_number']} rows. Keyed on "
        "prime award, subaward number and subrecipient UEI, "
        f"{first['sources']['sub_grant']['repeated_record_ids']} identities still repeat across "
        f"{first['sources']['sub_grant']['rows_with_repeated_record_id']} rows "
        f"(including {first['sources']['sub_grant']['identical_raw_rows']} exact duplicate rows). "
        "The endpoint offers no unique row key; the kernel refuses these rows as ambiguous.",
    ]
    for name, result in first["rollups"].items():
        reason = f" ({result['reason']})" if result["reason"] else ""
        lines.append(f"- Rollup, {name.replace('_', ' ')}: {result['outcome']}{reason}.")
    lines += [
        "",
        "Direction (prime contracts; origin is the federal government, destination the recipient, "
        "with place of performance as the tie-breaker):",
        "",
    ]
    lines += [f"- {k}: {v}" for k, v in prime["direction"].items()]
    lines += [
        "",
        "Awards performed in Puerto Rico but paid to recipients located elsewhere total "
        f"{prime['performed_in_pr_amount']} USD and read as `PERFORMED_IN_PR`.",
        "",
        "## Stability between first and last retrieval",
        "",
        "Records are matched by record id, so reused subaward ids collapse to one entry here.",
        "",
        "| Source | In both | Only first | Only last | Amount changed | Any field changed |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for kind, s in report["stability_first_to_last"].items():
        lines.append(
            f"| {kind} | {s['in_both']} | {s['only_in_first']} | {s['only_in_second']} | "
            f"{s['amount_changed']} | {s['any_field_changed']} |"
        )
    lines += [
        "",
        "## Failure modes",
        "",
        "Observed means the data contained the condition. Whether the kernel's guard held is in "
        "the evidence column.",
        "",
        "| ID | Failure | Observed | Evidence |",
        "|---|---|---|---|",
    ]
    for fm in report["failure_modes"]:
        lines.append(
            f"| {fm['id']} | {fm['failure']} | {'yes' if fm['observed'] else 'no'} | {fm['evidence']} |"
        )
    lines += ["", "## Adapter findings", ""]
    lines += [f"- {finding}" for finding in report["adapter_findings"]]
    return "\n".join(lines) + "\n"


def _write(report: dict[str, Any], json_path: Path, md_path: Path) -> None:
    json_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("acquire")
    a.add_argument("--fy", type=int, required=True)
    a.add_argument("--out", type=Path, required=True)
    m = sub.add_parser("measure")
    m.add_argument("--snapshot", type=Path, action="append", required=True)
    m.add_argument("--json", type=Path, default=OUT_JSON)
    m.add_argument("--md", type=Path, default=OUT_MD)
    c = sub.add_parser("check")
    c.add_argument("--json", type=Path, default=OUT_JSON)
    c.add_argument("--md", type=Path, default=OUT_MD)
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "acquire":
        acquire(args.fy, args.out)
        return 0
    if args.command == "measure":
        _write(build_report(args.snapshot), args.json, args.md)
        print(f"wrote {args.json} and {args.md}")
        return 0
    report = json.loads(args.json.read_text(encoding="utf-8"))
    current = args.md.exists() and args.md.read_text(encoding="utf-8") == render_markdown(report)
    print("current" if current else "stale")
    return 0 if current else 1


if __name__ == "__main__":
    raise SystemExit(main())
