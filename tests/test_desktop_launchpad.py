"""MoneySweep's Launch Pad declaration (desktop/config.py).

The screen itself lives in the shared prii_desktop runtime; these tests keep the
declaration true to this repository. They skip when the installed runtime
predates the Launch Pad.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

launchpad = pytest.importorskip("prii_desktop.launchpad")

from prii_desktop import DesktopConfig  # noqa: E402

from desktop import config  # noqa: E402

ROOT = Path(config.REPO_ROOT)
BACKEND = ROOT / "server" / "backend"
# server/backend/case_manager_* is a separate app the desktop does not serve.
NOT_MOUNTED = ("case_manager_api.py", "case_manager_app.py")

# Every non-GET route of the desktop app (server/backend/desktop_app.py), with
# its router prefix applied. Each writes: stored API keys and credentials,
# uploads, materialization runs and audits (a dry run still writes a receipt).
WRITES = [
    ("POST", "/api-keys/{name}"),
    ("PUT", "/materialization/credentials/{key_name}"),
    ("DELETE", "/materialization/credentials/{key_name}"),
    ("POST", "/materialization/offline/upload"),
    ("POST", "/materialization/offline/{source_id}/run"),
    ("POST", "/materialization/api/run"),
    ("POST", "/materialization/hud-drgr/audits"),
]


def _spec():
    return launchpad.launchpad_spec(DesktopConfig.from_module(config))


def test_declaration_is_valid_two_mode_without_a_credential():
    spec = _spec()
    assert spec is not None and spec.has_modes
    assert spec.operator.token_env is None


def test_start_pages_are_real_tabs():
    dashboard = (ROOT / "dashboard/src/pages/Dashboard.jsx").read_text()
    for page in _spec().start_pages:
        assert page.route.startswith("/?tab="), page.route
        assert f"'{page.route.removeprefix('/?tab=')}'" in dashboard, page.route


def test_every_non_get_route_is_classified():
    """A new non-GET route under server/backend fails here until classified.

    Every module counts unless it is listed in NOT_MOUNTED, so a new router is
    covered before anyone remembers it. A read-only route (search, filter,
    query, export download) needs an allow entry in LAUNCHPAD["guest_guard"];
    a write only needs adding to WRITES.
    """
    sources = "\n".join(
        path.read_text()
        for path in sorted(BACKEND.rglob("*.py"))
        if path.name not in NOT_MOUNTED and "tests" not in path.parts
    )
    declared = re.findall(r"@\w+\.(post|put|patch|delete|api_route)\(", sources)
    assert sorted(declared) == sorted(m.lower() for m, _ in WRITES), declared
    assert "add_api_route(" not in sources


def test_a_guest_is_allowed_no_write_because_none_is_a_pure_read(monkeypatch):
    assert _spec().guest_allow == ()
    guard = launchpad.GuestGuard(None, _spec().guest_allow)
    monkeypatch.setenv(launchpad.ACCESS_MODE_ENV, "guest")
    for method, path in WRITES:
        assert not guard.allowed(method, re.sub(r"\{[^}]+\}", "x", path)), path


def test_options_bind_variables_the_code_reads():
    code = (ROOT / "scripts/audit_hud_drgr_authorized_sources.py").read_text()
    for option in _spec().options:
        assert f'"{option.env}"' in code, option.env


def test_status_reads_the_bootstrapped_workspace(tmp_path, monkeypatch):
    data_root = tmp_path / "data"
    (data_root / "canonical_v1").mkdir(parents=True)
    (data_root / "canonical_v1" / "contracts.csv").write_text("id\n1\n2\n")
    (data_root / "canonical_v1" / "entities.csv").write_text("id\n1\n")
    (tmp_path / "receipts" / "materialization_runs").mkdir(parents=True)
    (tmp_path / "receipts" / "materialization_runs" / "run-1.json").write_text("{}")
    monkeypatch.setenv("MONEYSWEEP_DATA_ROOT", str(data_root))
    monkeypatch.setenv(config.DATA_ENV_VAR, str(tmp_path))

    rows = {row["label"]: row for row in config._launchpad_status()}

    assert rows["Canonical tables"]["value"] == "2 contracts, 1 entities"
    assert rows["Materialization runs"]["value"] == "1"
    assert rows["Release status"]["status"] in {"info", "pass"}


def test_status_falls_back_to_the_bundled_seed(monkeypatch):
    monkeypatch.delenv("MONEYSWEEP_DATA_ROOT", raising=False)
    monkeypatch.delenv(config.DATA_ENV_VAR, raising=False)
    rows = {row["label"]: row for row in config._launchpad_status()}
    assert rows["Canonical tables"]["status"] == "pass"
    assert rows["Materialization runs"]["value"] == "None yet"
