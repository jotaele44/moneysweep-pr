"""Audit coverage of frozen influence-graph rows without admitting transactions."""

import csv
import hashlib
import io

FIELDS = (
    "source",
    "target",
    "edge_type",
    "weight",
    "source_dataset",
    "evidence_id",
    "confidence",
    "claim_tier",
    "manual_review_required",
    "flow_type",
    "transaction_type",
    "flow_amount_state",
)
REASON = "MISSING_STABLE_EDGE_ID"


def audit(raw: bytes, expected_sha256: str, ledger: object) -> dict[str, int]:
    """Count unresolved rows only; hash-qualified ordinals are not edge IDs."""
    digest = hashlib.sha256(raw).hexdigest()
    if digest != expected_sha256:
        raise ValueError("HASH_MISMATCH")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("INVALID_HEADER")
    expected = set()
    for ordinal, row in enumerate(reader, 1):
        if None in row or any(value is None for value in row.values()):
            raise ValueError("INVALID_WIDTH")
        if row["flow_type"].strip():
            if row["edge_type"].strip() or not row["transaction_type"].strip():
                raise ValueError("INVALID_FLOW_MARKER")
            expected.add(f"{digest}#{ordinal}")
        elif row["transaction_type"].strip() or row["flow_amount_state"].strip():
            raise ValueError("PARTIAL_FLOW_MARKER")
    if not isinstance(ledger, list):
        raise ValueError("INVALID_LEDGER")
    seen = set()
    for entry in ledger:
        if not isinstance(entry, dict) or set(entry) != {"locator", "status", "reason"}:
            raise ValueError("INVALID_ENTRY")
        locator = entry["locator"]
        if not isinstance(locator, str) or locator not in expected:
            raise ValueError("UNKNOWN_LOCATOR")
        if locator in seen:
            raise ValueError("DUPLICATE_LOCATOR")
        if (entry["status"], entry["reason"]) != ("UNRESOLVED", REASON):
            raise ValueError("UNPROVEN_DISPOSITION")
        seen.add(locator)
    if seen != expected:
        raise ValueError("MISSING_LOCATOR")
    return {"flow_rows": len(expected), "admitted": 0, "unresolved": len(seen)}
