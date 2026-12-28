"""How a FEC Schedule E independent expenditure is split into rows.

A Schedule E line says a committee paid a vendor (for ads, mailers, canvassing) to support or
oppose a candidate. The money went to the vendor, not to the candidate. Both emitters
(``moneysweep.political_finance.flow_graph`` and ``scripts/build_campaign_finance_entities.py``)
therefore write each line as:

- a stance link, committee to candidate: ``ADVOCATES_FOR``, no amount, with ``stance``
  ``SUPPORT``, ``OPPOSE`` or ``UNKNOWN``. It is always written.
- a money flow, committee to payee: ``flow_type`` ``MONEY_INDEPENDENT_EXPENDITURE``,
  ``transaction_type`` ``INDEPENDENT_EXPENDITURE``, with the candidate kept as context. It is
  written only when the line names a payee.

A line with no payee (every CSV downloaded before 2026-12-28 has none) gets the stance link
only, with ``payee_missing`` set and the source amount kept as ``unattributed_amount_text``.
No payee is invented and no money edge points at the candidate.

``memo_or_notice`` marks memo lines (which itemize a parent line) and 24/48-hour notices (which
a periodic filing later repeats). They are flagged, not removed: summing every flow can count
the same money twice.
"""

from __future__ import annotations

import math
from typing import Mapping

FLOW_TYPE = "MONEY_INDEPENDENT_EXPENDITURE"
TRANSACTION_TYPE = "INDEPENDENT_EXPENDITURE"

SUPPORT = "SUPPORT"
OPPOSE = "OPPOSE"
UNKNOWN = "UNKNOWN"

# Columns both emitters add to their edge frames. Empty on rows that are not Schedule E.
IE_COLUMNS = [
    "stance",
    "candidate_entity_id",
    "payee_missing",
    "unattributed_amount_text",
    "memo_or_notice",
]


def _text(value: object) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    return str(value).strip()


def stance(indicator: object) -> str:
    """``SUPPORT`` for an S indicator, ``OPPOSE`` for an O one, else ``UNKNOWN``.

    A blank or unrecognized indicator is ``UNKNOWN``; it is never assumed to be support.
    """
    text = _text(indicator).upper()
    if text.startswith("S"):
        return SUPPORT
    if text.startswith("O"):
        return OPPOSE
    return UNKNOWN


def payee(row: Mapping[str, object]) -> tuple[str, str] | None:
    """The payee's (name, state) as filed, or None when the line names no payee."""
    name = _text(row.get("payee_name"))
    if not name:
        return None
    return name, _text(row.get("payee_state")).upper()


def memo_or_notice(row: Mapping[str, object]) -> bool:
    """True for a memo line or a 24/48-hour notice, which other lines can repeat."""
    notice = _text(row.get("is_notice")).lower() in {"true", "t", "1", "y", "yes"}
    return bool(_text(row.get("memo_code"))) or notice


def context(
    row: Mapping[str, object], *, candidate_entity_id: str, amount_key: str
) -> dict[str, dict[str, str]]:
    """The ``IE_COLUMNS`` values for a line's stance link and for its flow.

    Returns ``{"link": ..., "flow": ...}``. The flow values apply only when ``payee(row)`` is
    not None.
    """
    found = payee(row) is not None
    flags = {"memo_or_notice": "true" if memo_or_notice(row) else "false"}
    side = stance(row.get("support_oppose_indicator"))
    link = {
        "stance": side,
        "candidate_entity_id": "",
        "payee_missing": "false" if found else "true",
        "unattributed_amount_text": "" if found else _text(row.get(amount_key)),
        **flags,
    }
    flow = {
        "stance": side,
        "candidate_entity_id": candidate_entity_id,
        "payee_missing": "false",
        "unattributed_amount_text": "",
        **flags,
    }
    return {"link": link, "flow": flow}
