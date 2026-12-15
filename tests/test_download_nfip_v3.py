"""download_nfip reads OpenFEMA's v3 NfipClaims dataset.

OpenFEMA retired v2 FimaNfipClaims (404 on the 2026-12-01 monthly run). v3 renamed
floodZone to ratedFloodZone, which now feeds the flood_zone column. Network is mocked.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

import scripts.download_nfip as nfip


def _v3_record(**overrides):
    record = {
        "reportedCity": "Currently Unavailable",
        "reportedZipCode": "00901",
        "countyCode": "72127",
        "ratedFloodZone": "AE",
        "floodZoneCurrent": "VE",
        "occupancyType": 1,
        "dateOfLoss": "2017-09-20T00:00:00.000Z",
        "yearOfLoss": 2017,
        "totalBuildingInsuranceCoverage": 150000,
        "totalContentsInsuranceCoverage": 50000,
        "amountPaidOnBuildingClaim": 1200.5,
        "amountPaidOnContentsClaim": 300,
        "buildingDamageAmount": 2000,
        "contentsDamageAmount": 400,
        "originalNBDate": "2010-01-01T00:00:00.000Z",
    }
    record.update(overrides)
    return record


@pytest.mark.unit
def test_endpoint_is_v3_nfip_claims() -> None:
    assert nfip.OPENFEMA_URL == "https://www.fema.gov/api/open/v3/NfipClaims"


@pytest.mark.unit
def test_flood_zone_comes_from_rated_flood_zone_not_current_map() -> None:
    df = nfip._records_to_df([_v3_record()])
    assert list(df.columns) == nfip.OUTPUT_COLUMNS
    row = df.iloc[0]
    assert row["flood_zone"] == "AE"
    assert row["county_code"] == "72127"
    assert row["year_of_loss"] == 2017


@pytest.mark.unit
def test_run_reads_the_v3_payload_key(tmp_path) -> None:
    page = MagicMock()
    page.status_code = 200
    page.json.return_value = {"NfipClaims": [_v3_record()]}
    page.raise_for_status.return_value = None
    session = MagicMock()
    session.get.return_value = page

    with patch.object(nfip, "_session", return_value=session):
        result = nfip._run(root=tmp_path, force=True)

    assert session.get.call_args.args[0] == nfip.OPENFEMA_URL
    out = tmp_path / "data" / "staging" / "processed" / "pr_nfip_claims.csv"
    df = pd.read_csv(out, dtype=str)
    assert len(df) == 1
    assert df.iloc[0]["flood_zone"] == "AE"
    assert result["rows"] == 1
