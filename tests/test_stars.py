import json

import httpx2

from awesome_jj_tools.entries import GitHubRepoRef
from awesome_jj_tools.stars import (
    StarMover,
    compute_movers,
    current_stars,
    render_report,
    run,
)


def _ref(owner="x", repo="a", name="a"):
    return GitHubRepoRef(
        owner=owner,
        repo=repo,
        url=f"https://github.com/{owner}/{repo}",
        entry_name=name,
    )


def test_star_mover_relative_growth():
    mover = StarMover(name="a", url="u", previous=100, current=120)
    assert mover.relative_growth == 0.2


def test_star_mover_relative_growth_from_zero_previous():
    assert StarMover(name="a", url="u", previous=0, current=5).relative_growth == float("inf")
    assert StarMover(name="a", url="u", previous=0, current=0).relative_growth == 0.0


def test_compute_movers_skips_repo_with_no_prior_snapshot():
    ref = _ref()
    movers = compute_movers([ref], previous={}, current={ref.url: 100})
    assert movers == []


def test_compute_movers_includes_repo_at_threshold_boundary():
    ref = _ref()
    movers = compute_movers([ref], previous={ref.url: 100}, current={ref.url: 115}, threshold=0.15)
    assert len(movers) == 1
    assert movers[0].relative_growth == 0.15


def test_compute_movers_excludes_below_threshold():
    ref = _ref()
    movers = compute_movers([ref], previous={ref.url: 100}, current={ref.url: 110}, threshold=0.15)
    assert movers == []


def test_compute_movers_excludes_negative_growth():
    ref = _ref()
    movers = compute_movers([ref], previous={ref.url: 100}, current={ref.url: 50}, threshold=0.15)
    assert movers == []


def test_compute_movers_sorted_descending_by_growth():
    ref_a = _ref(owner="x", repo="a", name="a")
    ref_b = _ref(owner="x", repo="b", name="b")
    movers = compute_movers(
        [ref_a, ref_b],
        previous={ref_a.url: 100, ref_b.url: 100},
        current={ref_a.url: 150, ref_b.url: 300},
    )
    assert [m.name for m in movers] == ["b", "a"]


def test_current_stars_keeps_previous_count_when_lookup_failed():
    ok, gone, never_seen = _ref(repo="ok"), _ref(repo="gone"), _ref(repo="never")
    current = current_stars(
        [ok, gone, never_seen], {ok.url: {"stargazers_count": 42}}, previous={gone.url: 7}
    )
    assert current == {ok.url: 42, gone.url: 7}


async def test_run_survives_a_deleted_repo(serve, monkeypatch, tmp_path):
    monkeypatch.setenv("GH_TOKEN", "t")
    entries = tmp_path / "entries.yaml"
    entries.write_text("tools:\n  - name: a\n    url: https://github.com/x/a\n", encoding="utf-8")
    snapshot = tmp_path / "stars.json"
    snapshot.write_text('{"https://github.com/x/a": 100}', encoding="utf-8")
    serve(lambda _: httpx2.Response(404, json={"message": "Not Found"}))

    _report, has_findings = await run(entries, snapshot)
    assert has_findings is False
    assert json.loads(snapshot.read_text(encoding="utf-8")) == {"https://github.com/x/a": 100}


def test_render_report_empty():
    assert "No repos crossed" in render_report([])


def test_render_report_lists_movers():
    mover = StarMover(name="a", url="u", previous=100, current=150)
    output = render_report([mover])
    assert "a" in output and "100" in output and "150" in output and "50%" in output


async def test_run_reads_star_counts_from_github(serve, monkeypatch, tmp_path):
    monkeypatch.setenv("GH_TOKEN", "t")
    entries = tmp_path / "entries.yaml"
    entries.write_text("tools:\n  - name: a\n    url: https://github.com/x/a\n", encoding="utf-8")
    snapshot = tmp_path / "stars.json"
    snapshot.write_text('{"https://github.com/x/a": 100}', encoding="utf-8")

    def handler(request):
        assert request.headers["X-GitHub-Api-Version"]
        assert request.url.path == "/repos/x/a"
        return httpx2.Response(200, json={"stargazers_count": 150})

    serve(handler)
    report, has_findings = await run(entries, snapshot)
    assert "100 → 150" in report
    assert has_findings
