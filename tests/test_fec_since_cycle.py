"""--since-cycle on the FEC producers: the monthly schedule fetches only the current
cycle (registries/source_update_policy.yaml passes ``--since-cycle current``),
because a full 13-cycle pull does not fit the hosted runner's 60 minutes.

All network is mocked.
"""

from __future__ import annotations

import argparse
import json
from unittest.mock import patch

import pandas as pd
import pytest

import scripts.download_fec as fec
from scripts import download_fec_committees as committees


@pytest.mark.unit
def test_parse_since_cycle_accepts_current_and_even_years() -> None:
    assert fec.parse_since_cycle("current") == fec._current_fec_cycle()
    assert fec.parse_since_cycle(" CURRENT ") == fec._current_fec_cycle()
    assert fec.parse_since_cycle("2022") == 2022


@pytest.mark.unit
@pytest.mark.parametrize("value", ["2023", "1998", "3000", "x", ""])
def test_parse_since_cycle_rejects_odd_out_of_range_and_text(value: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        fec.parse_since_cycle(value)


@pytest.mark.unit
def test_schedule_a_fetches_only_cycles_from_since_cycle(tmp_path) -> None:
    fetched: list[int] = []

    def fake_fetch(session, cycle, sleep_s, logger, max_pages=None):
        fetched.append(cycle)
        return []

    with patch.object(fec, "_fetch_cycle", side_effect=fake_fetch):
        fec.run(root=tmp_path, api_key="k", force=True, since_cycle=fec.END_CYCLE)

    assert fetched == [fec.END_CYCLE]


@pytest.mark.unit
def test_schedule_a_without_since_cycle_still_fetches_every_cycle(tmp_path) -> None:
    fetched: list[int] = []

    def fake_fetch(session, cycle, sleep_s, logger, max_pages=None):
        fetched.append(cycle)
        return []

    with patch.object(fec, "_fetch_cycle", side_effect=fake_fetch):
        fec.run(root=tmp_path, api_key="k", force=True)

    assert fetched == list(range(fec.START_CYCLE, fec.END_CYCLE + 1, 2))


@pytest.mark.unit
def test_committees_schedule_b_and_e_use_only_cycles_from_since_cycle(tmp_path) -> None:
    seen: dict[str, list[int]] = {}

    def fake_disbursements(session, committee_ids, cycles, sleep_s, logger):
        seen["b"] = list(cycles)
        return []

    def fake_expenditures(session, cycles, sleep_s, logger):
        seen["e"] = list(cycles)
        return []

    committee = pd.DataFrame([{"committee_id": "C00000001", "name": "X"}])
    processed = tmp_path / "data" / "staging" / "processed"
    processed.mkdir(parents=True)
    committee.to_csv(processed / "pr_fec_committees.csv", index=False)

    with (
        patch.object(committees, "_fetch_disbursements", side_effect=fake_disbursements),
        patch.object(committees, "_fetch_independent_expenditures", side_effect=fake_expenditures),
    ):
        committees.run(root=tmp_path, api_key="k", since_cycle=committees.END_CYCLE)

    assert seen == {"b": [committees.END_CYCLE], "e": [committees.END_CYCLE]}
    manifest = json.loads(
        (tmp_path / "data/manifests/campaign_finance/fec_outflows_acquisition.json").read_text()
    )
    assert manifest["cycle_start"] == committees.END_CYCLE


@pytest.mark.unit
def test_monthly_policy_passes_since_cycle_current_to_both_fec_producers() -> None:
    from pathlib import Path

    from moneysweep.update_controller.policy import build_effective_policies

    policies = build_effective_policies(Path(__file__).resolve().parent.parent)
    for source_id in ("fec", "fec_committees"):
        assert policies[source_id].runner_args == ["--since-cycle", "current"]
        assert policies[source_id].cadence == "monthly"
