"""Political-finance money rows as entity-network ``MoneyFlowObservation`` records.

The entity-network kernel keeps money movement out of the relationship graph
(``moneysweep.entity_network.policy.assert_no_money_flow_as_relationship``). A receipt,
disbursement or committee transfer is therefore written as a money flow: every such row is
built through ``MoneyFlowObservation``, which validates it, and is persisted in the same
``political_transactions.csv`` frame as the relationship edges. A money row leaves
``edge_type`` empty and carries:

- ``flow_type``: the canonical crosswalk concept (``MONEY_CONTRIBUTION`` or ``MONEY_PAYMENT``);
- ``transaction_type``: the source subtype (``DONATED_TO``, ``DISBURSED_TO``, ``TRANSFERRED_TO``);
- ``flow_amount_state``: whether the source amount is an exact, non-negative decimal.

The source amount text is kept unchanged. Only an ``EXACT`` amount reaches the observation;
a negative amount (for example a refunded receipt) is flagged, never reversed or inferred.

Independent expenditures are not here: their target is the candidate the money is spent for
or against, not the payee, so a payer-to-payee observation would misstate them.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Iterable, Mapping

import pandas as pd

from moneysweep.entity_network import MoneyFlowObservation
from moneysweep.financial_classification_v1 import ObservationError, decimal_string

# Source subtype -> canonical concept in registries/relationship_vocabulary_crosswalk_v1.yaml.
FLOW_TYPES: dict[str, str] = {
    "DONATED_TO": "MONEY_CONTRIBUTION",
    "DISBURSED_TO": "MONEY_PAYMENT",
    "TRANSFERRED_TO": "MONEY_PAYMENT",
}
FLOW_COLUMNS = ["flow_type", "transaction_type", "flow_amount_state"]
CURRENCY = "USD"  # FEC, OCE and CEE report US dollars.

EXACT = "EXACT"
UNKNOWN = "UNKNOWN"
NEGATIVE = "NEGATIVE"
UNPARSEABLE = "UNPARSEABLE"


def amount_state(value: object) -> tuple[str | None, str]:
    """Return (normalized amount or None, state) for a source amount.

    A binary float is ``UNPARSEABLE``: it cannot hold cents exactly, so the source text is
    needed. The materializer reads every column as text.
    """
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, UNKNOWN
    if isinstance(value, float):
        return None, UNKNOWN if pd.isna(value) else UNPARSEABLE
    try:
        normalized = decimal_string(value.strip() if isinstance(value, str) else value)
    except ObservationError:
        return None, UNPARSEABLE
    if Decimal(normalized) < 0:
        return None, NEGATIVE
    return normalized, EXACT


def observation(row: Mapping[str, object]) -> MoneyFlowObservation:
    """Build the ``MoneyFlowObservation`` a persisted money row stands for."""
    amount, state = amount_state(row.get("amount"))
    date = str(row.get("transaction_date") or "").strip()
    return MoneyFlowObservation(
        flow_id=str(row["edge_id"]),
        payer_entity_id=str(row["source_entity_id"]),
        payee_entity_id=str(row["target_entity_id"]),
        flow_type=str(row["flow_type"]),
        source_manifestation_id=str(row["provenance"]),
        amount=amount if state == EXACT else None,
        currency=CURRENCY if state == EXACT else None,
        observed_date=date or None,
    )


def flow_row(
    *,
    flow_id: str,
    payer_entity_id: str,
    payee_entity_id: str,
    transaction_type: str,
    row: Mapping[str, object],
    source: str,
    record_id: str,
    amount_key: str = "",
    date_key: str = "",
    confidence: float = 1.0,
) -> dict[str, object]:
    """Validate one source record as a money flow and return its persisted row."""
    if transaction_type not in FLOW_TYPES:
        raise ValueError(f"{transaction_type} is not a political-finance money flow")
    source_amount = row.get(amount_key, "") if amount_key else ""
    _, state = amount_state(source_amount)
    persisted: dict[str, object] = {
        "edge_id": flow_id,
        "source_entity_id": payer_entity_id,
        "target_entity_id": payee_entity_id,
        "edge_type": "",
        "amount": source_amount,
        "transaction_date": row.get(date_key, "") if date_key else "",
        "cycle": row.get("cycle", ""),
        "support_oppose": "",
        "source_id": source,
        "source_record_id": record_id,
        "confidence": confidence,
        "provenance": f"{source}:{record_id}",
        "flow_type": FLOW_TYPES[transaction_type],
        "transaction_type": transaction_type,
        "flow_amount_state": state,
    }
    observation(persisted)  # raises if the row is not a valid money flow
    return persisted


def is_money_flow(row: Mapping[str, object]) -> bool:
    return bool(str(row.get("flow_type") or "").strip())


def money_flow_observations(frame: pd.DataFrame) -> list[MoneyFlowObservation]:
    """Read the money rows of a ``political_transactions`` frame back as observations."""
    if frame is None or frame.empty or "flow_type" not in frame.columns:
        return []
    rows: Iterable[Mapping[str, object]] = frame.fillna("").to_dict("records")
    return [observation(row) for row in rows if is_money_flow(row)]
