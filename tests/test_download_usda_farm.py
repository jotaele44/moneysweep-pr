"""USDA farm-subsidy producer: the USASpending agency filter must use ``name``.

USASpending rejects an agency filter keyed by ``toptier_code`` with HTTP 422, which
left ``usda_farm_subsidies`` empty in the 2026-12 monthly source update.
"""

from __future__ import annotations

import logging
from unittest.mock import patch

from scripts import download_usda_farm as usda


def test_payload_filters_usda_by_agency_name_and_pr():
    sent: list[dict] = []

    def _fake_post(session, url, payload, logger=None, config=None):
        sent.append(payload)
        return {
            "results": [{"Award ID": "A1", "Recipient Name": "FINCA", "Award Amount": 10.0}],
            "page_metadata": {"hasNext": False},
        }

    with patch.object(usda, "http_post_json", side_effect=_fake_post):
        rows = usda._fetch(object(), logging.getLogger("test"))

    assert len(rows) == 1
    assert len(sent) == 1
    filters = sent[0]["filters"]
    assert filters["agencies"] == [
        {"type": "awarding", "tier": "toptier", "name": "Department of Agriculture"}
    ]
    assert all("toptier_code" not in a for a in filters["agencies"])
    assert filters["recipient_locations"] == [{"country": "USA", "state": "PR"}]
    assert filters["award_type_codes"] == ["06", "10"]
