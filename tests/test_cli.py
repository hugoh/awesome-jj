from unittest.mock import AsyncMock, Mock, patch

import pytest

from awesome_jj_tools.cli import main


@pytest.fixture
def sweeps(monkeypatch):
    """Replace every sweep, so the report never touches the network or data/."""
    monkeypatch.setenv("GH_TOKEN", "t")
    fakes = {
        "discover.fetch_repo_infos": AsyncMock(return_value={"https://github.com/x/a": {}}),
        "redirects.run": Mock(return_value=("", False)),
    }
    for name in ("discover", "media", "releases", "stars"):
        fakes[f"{name}.run"] = AsyncMock(return_value=("", False))
    for target, fake in fakes.items():
        monkeypatch.setattr(f"awesome_jj_tools.{target}", fake)
    return fakes


def test_discovery_report_exits_2_when_a_sweep_crashes(sweeps, capsys):
    with patch("awesome_jj_tools.discover.run", side_effect=RuntimeError("boom")):
        assert main(["discovery-report"]) == 2
    assert "RuntimeError: boom" in capsys.readouterr().err


def test_discovery_report_looks_repos_up_once_for_both_sweeps(sweeps):
    assert main(["discovery-report"]) == 1
    sweeps["discover.fetch_repo_infos"].assert_awaited_once()
    infos = sweeps["discover.fetch_repo_infos"].return_value
    sweeps["discover.run"].assert_awaited_once_with(repo_infos=infos)
    sweeps["stars.run"].assert_awaited_once_with(repo_infos=infos)
