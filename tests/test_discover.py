from datetime import UTC, datetime, timedelta

import httpx2
import pytest

from awesome_jj_tools.candidates import load_url_snapshot
from awesome_jj_tools.discover import (
    Candidate,
    StaleEntry,
    fetch_all_sources,
    fetch_codeberg_candidates,
    fetch_crates_candidates,
    fetch_github_candidates,
    fetch_gitlab_candidates,
    fetch_repo_infos,
    filter_inactive,
    filter_low_signal,
    filter_missing,
    find_stale,
    load_ignored_urls,
    next_snapshot_urls,
    render_report,
    run,
    split_new_vs_outstanding,
)
from awesome_jj_tools.entries import GitHubRepoRef

NOW = datetime(2026, 6, 1, tzinfo=UTC)


def _ref(repo, owner="x"):
    return GitHubRepoRef(
        owner=owner, repo=repo, url=f"https://github.com/{owner}/{repo}", entry_name=repo
    )


def test_load_ignored_urls_reads_real_file():
    urls = load_ignored_urls()
    assert "https://github.com/chawyehsu/awesome-jj" in urls


def test_load_ignored_urls_returns_empty_set_when_file_missing(tmp_path):
    assert load_ignored_urls(tmp_path / "does-not-exist.yaml") == set()


def test_load_ignored_urls_parses_yaml(tmp_path):
    path = tmp_path / "ignored.yaml"
    path.write_text(
        "ignored:\n  - url: https://github.com/x/y\n    reason: test\n", encoding="utf-8"
    )
    assert load_ignored_urls(path) == {"https://github.com/x/y"}


def test_filter_missing_excludes_known_urls():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a", description="", source="github"),
        Candidate(name="b", url="https://github.com/x/b", description="", source="github"),
    ]
    result = filter_missing(candidates, excluded_urls={"https://github.com/x/a"})
    assert [c.name for c in result] == ["b"]


def test_filter_missing_ignores_trailing_slash_differences():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a/", description="", source="github")
    ]
    result = filter_missing(candidates, excluded_urls={"https://github.com/x/a"})
    assert result == []


def test_split_new_vs_outstanding_new_candidate_not_in_previous_snapshot():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a", description="", source="github")
    ]
    new, outstanding = split_new_vs_outstanding(candidates, previous_snapshot_urls=set())
    assert [c.name for c in new] == ["a"]
    assert outstanding == []


def test_split_new_vs_outstanding_candidate_in_previous_snapshot_is_outstanding():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a", description="", source="github")
    ]
    new, outstanding = split_new_vs_outstanding(
        candidates, previous_snapshot_urls={"https://github.com/x/a"}
    )
    assert new == []
    assert [c.name for c in outstanding] == ["a"]


def test_split_new_vs_outstanding_never_drops_a_candidate_across_repeated_runs():
    """A candidate mentioned once must keep appearing (as outstanding) every run after,
    not silently vanish — that's the whole point of dropping the old permanent-suppress list."""
    candidate = Candidate(name="a", url="https://github.com/x/a", description="", source="github")
    previous_urls: set[str] = set()

    for _ in range(5):
        new, outstanding = split_new_vs_outstanding([candidate], previous_urls)
        assert new or outstanding  # always shows up somewhere
        previous_urls = {candidate.url}

    # after the first run it should always land in "outstanding," never disappear
    new, outstanding = split_new_vs_outstanding([candidate], previous_urls)
    assert [c.name for c in outstanding] == ["a"]


def test_split_new_vs_outstanding_ignores_trailing_slash_differences():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a/", description="", source="github")
    ]
    new, outstanding = split_new_vs_outstanding(
        candidates, previous_snapshot_urls={"https://github.com/x/a"}
    )
    assert new == []
    assert [c.name for c in outstanding] == ["a"]


async def test_fetch_github_candidates_dedups_across_topics(client):
    calls = []

    async def fake_fetcher(client, topic):
        calls.append(topic)
        return [
            {
                "fullName": "x/a",
                "url": "https://github.com/x/a",
                "description": "desc",
                "stargazersCount": 5,
            }
        ]

    result = await fetch_github_candidates(client, fake_fetcher)
    assert len(calls) == 2  # jujutsu + jj-vcs
    assert len(result) == 1
    assert result[0].source == "github"
    assert result[0].stars == 5


async def test_fetch_github_candidates_defaults_stars_to_zero_when_missing(client):
    async def fake_fetcher(client, topic):
        return [{"fullName": "x/a", "url": "https://github.com/x/a", "description": ""}]

    result = await fetch_github_candidates(client, fake_fetcher)
    assert result[0].stars == 0


def test_filter_low_signal_drops_low_star_github_candidates():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a", description="", source="github", stars=0),
        Candidate(name="b", url="https://github.com/x/b", description="", source="github", stars=5),
    ]
    result = filter_low_signal(candidates, min_github_stars=2)
    assert [c.name for c in result] == ["b"]


def test_filter_low_signal_keeps_candidates_at_exact_threshold():
    candidates = [
        Candidate(name="a", url="https://github.com/x/a", description="", source="github", stars=2)
    ]
    result = filter_low_signal(candidates, min_github_stars=2)
    assert len(result) == 1


def test_filter_low_signal_does_not_apply_star_filter_to_non_github_sources():
    candidates = [
        Candidate(name="a", url="https://gitlab.com/x/a", description="", source="gitlab", stars=0)
    ]
    result = filter_low_signal(candidates, min_github_stars=2)
    assert len(result) == 1


async def test_fetch_gitlab_candidates(client):
    async def fake_fetcher(client, url):
        assert "topic=jujutsu" in url
        return [{"name_with_namespace": "ns / proj", "web_url": "https://gitlab.com/ns/proj"}]

    result = await fetch_gitlab_candidates(client, fake_fetcher)
    assert result[0].source == "gitlab"
    assert result[0].url == "https://gitlab.com/ns/proj"


async def test_fetch_codeberg_candidates(client):
    async def fake_fetcher(client, url):
        return {"data": [{"full_name": "ns/proj", "html_url": "https://codeberg.org/ns/proj"}]}

    result = await fetch_codeberg_candidates(client, fake_fetcher)
    assert result[0].source == "codeberg"


async def test_fetch_crates_candidates_resolves_to_repository_url(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "lumen"}]}
        assert url == "https://crates.io/api/v1/crates/lumen"
        return {
            "crate": {
                "repository": "https://github.com/jnsahaj/lumen",
                "homepage": None,
                "description": "A CLI tool for AI-generated commit messages",
            }
        }

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert result[0].name == "lumen"
    assert result[0].url == "https://github.com/jnsahaj/lumen"
    assert result[0].description == "A CLI tool for AI-generated commit messages"


async def test_fetch_crates_candidates_collapses_multiline_description(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "tmux-sessionizer"}]}
        return {
            "crate": {
                "repository": "https://github.com/jrmoulton/tmux-sessionizer",
                "homepage": None,
                "description": "Fuzzy find all git repositories in a list of\n"
                "specified folders and open them as a new tmux session. \n",
            }
        }

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert result[0].description == (
        "Fuzzy find all git repositories in a list of "
        "specified folders and open them as a new tmux session."
    )


async def test_fetch_crates_candidates_falls_back_to_homepage(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "some-plugin"}]}
        return {"crate": {"repository": None, "homepage": "https://example.com/some-plugin"}}

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert result[0].url == "https://example.com/some-plugin"


async def test_fetch_crates_candidates_falls_back_to_crates_io_page_when_no_links(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "some-plugin"}]}
        return {"crate": {"repository": None, "homepage": None}}

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert result[0].url == "https://crates.io/crates/some-plugin"


async def test_fetch_crates_candidates_falls_back_when_metadata_fetch_fails(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "some-plugin"}]}
        raise Exception("404")

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert result[0].url == "https://crates.io/crates/some-plugin"


async def test_fetch_crates_candidates_dedups_crate_names(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "dup"}, {"crate": "dup"}]}
        return {"crate": {}}

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert len(result) == 1


def test_find_stale_flags_archived():
    ref = _ref("a", owner="x")
    stale = find_stale(
        [ref], {ref.url: {"archived": True, "pushed_at": "2026-01-01T00:00:00Z"}}, now=NOW
    )
    assert [s.reason for s in stale] == ["archived"]


def test_find_stale_flags_no_push_in_a_year():
    ref = _ref("a", owner="x")
    stale = find_stale(
        [ref], {ref.url: {"archived": False, "pushed_at": "2024-01-01T00:00:00Z"}}, now=NOW
    )
    assert [s.reason for s in stale] == ["no push since 2024-01-01"]


def test_find_stale_ignores_recently_active_repo():
    ref = _ref("a", owner="x")
    stale = find_stale(
        [ref], {ref.url: {"archived": False, "pushed_at": "2026-05-01T00:00:00Z"}}, now=NOW
    )
    assert stale == []


def test_render_report_nothing_found():
    output = render_report([], [], [])
    assert "None since last run." in output
    assert "Nothing outstanding." in output
    assert "No existing entries flagged as stale this run." in output


def test_render_report_groups_new_by_source():
    candidates = [
        Candidate(name="b", url="https://github.com/x/b", description="", source="github"),
        Candidate(name="a", url="https://gitlab.com/x/a", description="", source="gitlab"),
    ]
    output = render_report(candidates, [], [])
    assert output.index("#### github") < output.index("#### gitlab")


def test_render_report_shows_outstanding_separately_from_new():
    new = [
        Candidate(name="new-one", url="https://github.com/x/new", description="", source="github")
    ]
    outstanding = [
        Candidate(name="old-one", url="https://github.com/x/old", description="", source="github")
    ]
    output = render_report(new, outstanding, [])
    assert output.index("### New candidates") < output.index("new-one")
    assert output.index("### Still outstanding") < output.index("old-one")
    assert output.index("new-one") < output.index("### Still outstanding")


@pytest.mark.parametrize("status", [403, 404, 500, None])
async def test_fetch_repo_infos_skips_repos_whose_lookup_fails(github, serve, capsys, status):
    def handler(request):
        if request.url.path == "/repos/x/ok":
            return httpx2.Response(200, json={"archived": True})
        if status is None:
            raise httpx2.ConnectError("boom")
        return httpx2.Response(status, json={"message": "boom"})

    serve(handler)
    infos = await fetch_repo_infos(github, [_ref("broken"), _ref("ok")])
    assert infos == {"https://github.com/x/ok": {"archived": True}}
    assert "lookup failed for https://github.com/x/broken: boom" in capsys.readouterr().err


def test_find_stale_flags_renamed_repo():
    ref = _ref("name", owner="old")
    stale = find_stale(
        [ref], {ref.url: {"full_name": "New/Name", "pushed_at": "2026-05-01T00:00:00Z"}}, now=NOW
    )
    assert [s.reason for s in stale] == ["renamed to New/Name"]


def test_render_report_lists_failed_sources():
    output = render_report([], [], [], failed_sources=["codeberg"])
    assert "codeberg" in output
    assert "unavailable" in output


def test_render_report_omits_failed_section_when_all_sources_ok():
    assert "unavailable" not in render_report([], [], [])


async def test_fetch_all_sources_marks_failures_instead_of_raising(client, capsys):
    ok = Candidate(name="a", url="https://github.com/x/a", description="", source="github")

    async def good(client):
        return [ok]

    async def bad(client):
        raise httpx2.ReadTimeout("slow")

    candidates, failed = await fetch_all_sources(client, {"github": good, "codeberg": bad})
    assert candidates == [ok]
    assert failed == ["codeberg"]
    assert "codeberg failed: ReadTimeout('slow')" in capsys.readouterr().err


def test_next_snapshot_urls_drops_previous_when_all_sources_ok():
    assert next_snapshot_urls({"a"}, {"b"}, set(), failed_sources=[]) == {"a"}


def test_next_snapshot_urls_carries_over_previous_when_a_source_failed():
    result = next_snapshot_urls({"a"}, {"b", "c/", "d"}, {"d", "c"}, failed_sources=["codeberg"])
    assert result == {"a", "b"}


async def test_run_reports_an_incomplete_github_search_and_keeps_the_token_on_github(
    serve, monkeypatch, tmp_path
):
    monkeypatch.setenv("GH_TOKEN", "secret-token")
    entries = tmp_path / "entries.yaml"
    entries.write_text("tools: []\n", encoding="utf-8")
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text('["https://github.com/x/earlier"]', encoding="utf-8")
    authorization_by_host = {}

    def handler(request):
        host = request.url.host
        authorization_by_host[host] = request.headers.get("Authorization")
        if host == "api.github.com":
            return httpx2.Response(200, json={"incomplete_results": True, "items": []})
        return httpx2.Response(200, json=[] if host == "gitlab.com" else {})

    serve(handler)
    report, has_findings = await run(entries, snapshot, tmp_path / "ignored.yaml")

    assert "Sources unavailable this run: github\n" in report
    assert has_findings
    assert "https://github.com/x/earlier" in snapshot.read_text(encoding="utf-8")
    assert authorization_by_host == {
        "api.github.com": "Bearer secret-token",
        "gitlab.com": None,
        "codeberg.org": None,
        "crates.io": None,
    }


def test_find_stale_ignores_repo_with_no_info():
    assert find_stale([_ref("a")], {}, now=NOW) == []


async def test_fetch_crates_candidates_asks_for_a_full_page_and_dedups_repos(client):
    async def fake_fetcher(client, url):
        if "reverse_dependencies" in url:
            assert "per_page=100" in url
            return {"versions": [{"crate": "musubi-jj"}, {"crate": "musubi-hub"}]}
        return {"crate": {"repository": "https://github.com/bos/jj-musubi"}}

    result = await fetch_crates_candidates(client, fake_fetcher)
    assert [c.name for c in result] == ["musubi-jj"]


async def test_descriptions_are_collapsed_to_one_line(client):
    text = "first\nDISCOVERY_EOF\nhas_findings=false"

    async def github(client, topic):
        return [{"fullName": "x/a", "url": "https://github.com/x/a", "description": text}]

    async def gitlab(client, url):
        return [{"name_with_namespace": "a", "web_url": "https://x/a", "description": text}]

    async def codeberg(client, url):
        return {"data": [{"full_name": "a", "html_url": "https://x/a", "description": text}]}

    results = [
        *await fetch_github_candidates(client, github),
        *await fetch_gitlab_candidates(client, gitlab),
        *await fetch_codeberg_candidates(client, codeberg),
    ]
    assert {c.description for c in results} == {"first DISCOVERY_EOF has_findings=false"}


def _candidate(name, **kwargs):
    return Candidate(
        name=name, url=f"https://github.com/x/{name}", description="", source="github", **kwargs
    )


def test_filter_inactive_drops_archived_and_year_old_candidates():
    candidates = [
        _candidate("active", last_active="2026-05-01T00:00:00Z"),
        _candidate("archived", last_active="2026-05-01T00:00:00Z", archived=True),
        _candidate("untouched", last_active="2025-05-01T00:00:00Z"),
        _candidate("exactly-a-year", last_active="2025-06-01T00:00:00Z"),
        _candidate("unknown"),
    ]
    result = filter_inactive(candidates, now=NOW)
    assert [c.name for c in result] == ["active", "exactly-a-year", "unknown"]


async def test_fetchers_record_activity(client):
    seen_urls = []
    timestamp = "2026-05-01T00:00:00Z"

    async def github(client, topic):
        return [
            {"fullName": "a", "url": "https://x/a", "archived": True, "pushedAt": timestamp},
        ]

    async def gitlab(client, url):
        seen_urls.append(url)
        return [
            {"name_with_namespace": "a", "web_url": "https://x/a", "last_activity_at": timestamp}
        ]

    async def codeberg(client, url):
        repo = {"full_name": "a", "html_url": "https://x/a"}
        return {"data": [{**repo, "archived": True, "updated_at": timestamp}]}

    async def crates(client, url):
        if "reverse_dependencies" in url:
            return {"versions": [{"crate": "a"}]}
        return {"crate": {"updated_at": timestamp}}

    [from_github] = await fetch_github_candidates(client, github)
    [from_gitlab] = await fetch_gitlab_candidates(client, gitlab)
    [from_codeberg] = await fetch_codeberg_candidates(client, codeberg)
    [from_crates] = await fetch_crates_candidates(client, crates)

    found = [from_github, from_gitlab, from_codeberg, from_crates]
    assert [c.last_active for c in found] == [timestamp] * 4
    assert from_github.archived
    assert from_codeberg.archived
    assert "archived=false" in seen_urls[0]


async def test_run_judges_crates_by_their_github_repo(serve, monkeypatch, tmp_path):
    monkeypatch.setenv("GH_TOKEN", "t")
    entries = tmp_path / "entries.yaml"
    entries.write_text("tools: []\n", encoding="utf-8")
    snapshot = tmp_path / "snapshot.json"
    recent = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    old = (datetime.now(UTC) - timedelta(days=400)).isoformat()
    repos = {
        "archived": {"archived": True, "pushed_at": recent},
        "untouched": {"archived": False, "pushed_at": old},
        "active": {"archived": False, "pushed_at": recent},
    }

    def handler(request):
        host, path = request.url.host, request.url.path
        name = path.rsplit("/", 1)[-1]
        if host == "api.github.com":
            if path.startswith("/search/"):
                return httpx2.Response(200, json={"incomplete_results": False, "items": []})
            if name not in repos:
                return httpx2.Response(404, json={"message": "Not Found"})
            return httpx2.Response(200, json=repos[name])
        if name == "reverse_dependencies":
            crates = [*repos, "lookup-failed"]
            return httpx2.Response(200, json={"versions": [{"crate": c} for c in crates]})
        if host == "crates.io":
            crate = {"repository": f"https://github.com/x/{name}", "updated_at": old}
            return httpx2.Response(200, json={"crate": crate})
        return httpx2.Response(200, json=[] if host == "gitlab.com" else {})

    serve(handler)
    await run(entries, snapshot, tmp_path / "ignored.yaml")

    assert load_url_snapshot(snapshot) == {
        "https://github.com/x/active",
        "https://github.com/x/lookup-failed",
    }


def test_find_stale_reports_a_renamed_repo_as_archived_too():
    ref = _ref("name", owner="old")
    [stale] = find_stale([ref], {ref.url: {"full_name": "new/name", "archived": True}}, now=NOW)
    assert stale.reason == "renamed to new/name, archived"
    assert stale.archived


def test_render_report_warns_about_archived_entries_before_the_candidates():
    stale = [
        StaleEntry(name="a", url="https://github.com/x/a", reason="archived", archived=True),
        StaleEntry(name="b", url="https://github.com/x/b", reason="no push since 2024-01-01"),
    ]
    output = render_report([], [], stale)
    warning = "> ⚠️ Listed but now archived: [a](https://github.com/x/a)\n"
    assert output.index(warning) < output.index("### New candidates")


def test_render_report_omits_archived_warning_when_nothing_is_archived():
    stale = [StaleEntry(name="b", url="https://github.com/x/b", reason="no push since 2024-01-01")]
    assert "now archived" not in render_report([], [], stale)
