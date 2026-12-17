"""Persisted money rows built through ``MoneyFlowObservation``.

The kernel keeps money movement out of the relationship graph
(``assert_no_money_flow_as_relationship``). An emitter that writes money rows into a frame
shared with relationship edges leaves the relationship-type column empty and adds:

- ``flow_type``: the canonical crosswalk concept (a ``MONEY_*`` concept);
- ``transaction_type``: the emitter's source subtype;
- ``flow_amount_state``: whether the source amount is an exact, non-negative decimal.

The source amount text is kept unchanged. Only an ``EXACT`` amount reaches the observation;
a negative amount (a refund or correction) is flagged, never reversed or inferred.
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd

from moneysweep.financial_classification_v1 import ObservationError, decimal_string

from .models import MoneyFlowObservation

FLOW_COLUMNS = ["flow_type", "transaction_type", "flow_amount_state"]

EXACT = "EXACT"
UNKNOWN = "UNKNOWN"
NEGATIVE = "NEGATIVE"
UNPARSEABLE = "UNPARSEABLE"
AMOUNT_STATES = (EXACT, UNKNOWN, NEGATIVE, UNPARSEABLE)


def amount_state(value: object) -> tuple[str | None, str]:
    """Return (normalized amount or None, state) for a source amount.

    A binary float is ``UNPARSEABLE``: it cannot hold cents exactly, so the source text is
    needed. Text such as ``1,000`` or ``$5`` is ``UNPARSEABLE`` too; nothing is coerced.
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


def build_observation(
    *,
    flow_id: str,
    payer_entity_id: str,
    payee_entity_id: str,
    flow_type: str,
    source_manifestation_id: str,
    amount: object,
    currency: str,
    observed_date: object = None,
) -> MoneyFlowObservation:
    """Validate one money row as a ``MoneyFlowObservation``; raises if it is not one."""
    normalized, state = amount_state(amount)
    date = str(observed_date or "").strip()
    return MoneyFlowObservation(
        flow_id=str(flow_id),
        payer_entity_id=str(payer_entity_id),
        payee_entity_id=str(payee_entity_id),
        flow_type=str(flow_type),
        source_manifestation_id=str(source_manifestation_id),
        amount=normalized if state == EXACT else None,
        currency=currency if state == EXACT else None,
        observed_date=date or None,
    )


def flow_fields(flow_type: str, transaction_type: str, amount: object) -> dict[str, str]:
    """The three flow columns for a persisted money row."""
    return {
        "flow_type": flow_type,
        "transaction_type": transaction_type,
        "flow_amount_state": amount_state(amount)[1],
    }
