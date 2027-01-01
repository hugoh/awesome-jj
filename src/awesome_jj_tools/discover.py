"""Sweep GitHub/GitLab/Codeberg/crates.io for candidates, and flag stale existing entries."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx2
import yaml
from asyncgh import GhError, GitHubClient

from awesome_jj_tools.candidates import (
    filter_missing,
    load_url_snapshot,
    next_snapshot_urls,
    save_url_snapshot,
    split_new_vs_outstanding,
)
from awesome_jj_tools.entries import (
    DEFAULT_ENTRIES_PATH,
    GitHubRepoRef,
    all_urls,
    github_repo_ref,
    github_repos,
    load_entries,
)
from awesome_jj_tools.http import (
    get_json,
    gh_repo_info,
    gh_search_repos,
    new_client,
    parallel_map,
)

DEFAULT_CANDIDATES_SNAPSHOT_PATH = DEFAULT_ENTRIES_PATH.parent / "candidates-snapshot.json"
DEFAULT_IGNORED_PATH = DEFAULT_ENTRIES_PATH.parent / "ignored.yaml"

STALE_AFTER = timedelta(days=365)

GITHUB_TOPICS = ["jujutsu", "jj-vcs"]
GITLAB_TOPIC = "jujutsu"
CODEBERG_QUERY = "jujutsu"
CRATES_RDEP_CRATE = "jj-lib"

# GitHub's jujutsu/jj-vcs topics are tagged on plenty of dotfiles repos,
# personal experiments, and agent-generated toys with zero real traction —
# a real run against this topic found 111 candidates, 53 of them at 0-1
# stars. This is a coarse, easily-explained proxy for "has anyone but the
# author looked at this," not a judgment on quality — CONTRIBUTING.md's
# actual bar still applies to whatever clears it.
MIN_GITHUB_STARS = 2


@dataclass(frozen=True)
class Candidate:
    name: str
    url: str
    description: str
    source: str
    stars: int = 0
    archived: bool = False
    last_active: str | None = None


@dataclass(frozen=True)
class StaleEntry:
    name: str
    url: str
    reason: str
    archived: bool = False


def _one_line(text: str | None) -> str:
    """Free text from strangers, safe to put in one line of the Markdown report."""
    return " ".join((text or "").split())


async def fetch_github_candidates(
    client: GitHubClient,
    fetcher: Callable[[GitHubClient, str], Awaitable[list[dict[str, Any]]]] = gh_search_repos,
) -> list[Candidate]:
    candidates: dict[str, Candidate] = {}
    results = await asyncio.gather(*(fetcher(client, topic) for topic in GITHUB_TOPICS))
    for repos in results:
        for repo in repos:
            url = repo["url"]
            candidates[url] = Candidate(
                name=repo["fullName"],
                url=url,
                description=_one_line(repo.get("description")),
                source="github",
                stars=repo.get("stargazersCount") or 0,
                archived=bool(repo.get("archived")),
                last_active=repo.get("pushedAt"),
            )
    return list(candidates.values())


async def fetch_gitlab_candidates(
    client: httpx2.AsyncClient,
    fetcher: Callable[[httpx2.AsyncClient, str], Awaitable[Any]] = get_json,
) -> list[Candidate]:
    projects = await fetcher(
        client,
        f"https://gitlab.com/api/v4/projects?topic={GITLAB_TOPIC}&archived=false"
        "&order_by=last_activity_at&per_page=100",
    )
    return [
        Candidate(
            name=p["name_with_namespace"],
            url=p["web_url"],
            description=_one_line(p.get("description")),
            source="gitlab",
            last_active=p.get("last_activity_at"),
        )
        for p in projects
    ]


async def fetch_codeberg_candidates(
    client: httpx2.AsyncClient,
    fetcher: Callable[[httpx2.AsyncClient, str], Awaitable[Any]] = get_json,
) -> list[Candidate]:
    result = await fetcher(
        client, f"https://codeberg.org/api/v1/repos/search?q={CODEBERG_QUERY}&limit=50"
    )
    return [
        Candidate(
            name=r["full_name"],
            url=r["html_url"],
            description=_one_line(r.get("description")),
            source="codeberg",
            archived=bool(r.get("archived")),
            last_active=r.get("updated_at"),
        )
        for r in result.get("data", [])
    ]


async def fetch_crates_candidates(
    client: httpx2.AsyncClient,
    fetcher: Callable[[httpx2.AsyncClient, str], Awaitable[Any]] = get_json,
) -> list[Candidate]:
    # shortcut: one page of 100, the API's maximum; there were 42 in 2026-12.
    result = await fetcher(
        client,
        f"https://crates.io/api/v1/crates/{CRATES_RDEP_CRATE}/reverse_dependencies?per_page=100",
    )
    crate_names: list[str] = []
    for dep in result.get("versions", result.get("dependencies", [])):
        crate_id = dep.get("crate") or dep.get("crate_id")
        if crate_id and crate_id not in crate_names:
            crate_names.append(crate_id)

    async def resolve(name: str) -> Candidate:
        # crates.io's own crate page is almost never the useful link — most of these
        # are already listed here by their GitHub repo (e.g. `lumen`), just not
        # reachable from a bare reverse-deps entry. Resolve to `repository`/`homepage`
        # so filter_missing can actually recognize "already have this one."
        crates_io_url = f"https://crates.io/crates/{name}"
        try:
            info = await fetcher(client, f"https://crates.io/api/v1/crates/{name}")
        except Exception:  # noqa: BLE001 - fall back to the crates.io page itself
            return Candidate(name=name, url=crates_io_url, description="", source="crates.io")

        crate = info.get("crate", {})
        url = crate.get("repository") or crate.get("homepage") or crates_io_url
        description = _one_line(crate.get("description"))
        return Candidate(
            name=name,
            url=url,
            description=description,
            source="crates.io",
            last_active=crate.get("updated_at"),
        )

    # crates.io asks crawlers to go slowly, so resolve one crate at a time.
    candidates = await parallel_map(resolve, crate_names, max_concurrency=1)
    by_url: dict[str, Candidate] = {}
    for candidate in candidates:
        by_url.setdefault(candidate.url.rstrip("/"), candidate)
    return list(by_url.values())


def load_ignored_urls(path: Path = DEFAULT_IGNORED_PATH) -> set[str]:
    """URLs that legitimately keep surfacing but should never be reported — see ignored.yaml."""
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return {item["url"] for item in data.get("ignored", [])}


def filter_low_signal(
    candidates: list[Candidate], min_github_stars: int = MIN_GITHUB_STARS
) -> list[Candidate]:
    """Drop near-zero-traction GitHub noise. Other sources have no comparable signal yet."""
    return [c for c in candidates if c.source != "github" or c.stars >= min_github_stars]


async def fetch_repo_infos(
    client: GitHubClient,
    repo_refs: list[GitHubRepoRef],
    fetcher: Callable[[GitHubClient, str, str], Awaitable[dict[str, Any]]] = gh_repo_info,
) -> dict[str, dict[str, Any]]:
    """GitHub's repo details by entry URL; a repo whose lookup fails is left out."""

    async def fetch_one(ref: GitHubRepoRef) -> tuple[str, dict[str, Any]] | None:
        try:
            return ref.url, await fetcher(client, ref.owner, ref.repo)
        except GhError as e:
            print(f"warning: lookup failed for {ref.url}: {e}", file=sys.stderr)
            return None

    results = await parallel_map(fetch_one, repo_refs)
    return dict(r for r in results if r is not None)


async def with_github_activity(
    client: GitHubClient, candidates: list[Candidate]
) -> list[Candidate]:
    """Judge crates by their GitHub repo, which can be active long after the last publish.

    A failed lookup leaves the activity unknown, so the candidate is still reported.
    """
    refs = [
        ref
        for c in candidates
        if c.source == "crates.io" and (ref := github_repo_ref(c.url, c.name))
    ]
    infos = await fetch_repo_infos(client, refs)
    activity = {
        ref.url: {
            "archived": bool(infos.get(ref.url, {}).get("archived")),
            "last_active": infos.get(ref.url, {}).get("pushed_at"),
        }
        for ref in refs
    }
    return [
        replace(c, **activity[c.url]) if c.source == "crates.io" and c.url in activity else c
        for c in candidates
    ]


def _untouched_since(timestamp: str | None, now: datetime) -> datetime | None:
    """When the project was last active, if that is longer ago than STALE_AFTER."""
    if not timestamp:
        return None
    last_active = datetime.fromisoformat(timestamp)
    return last_active if now - last_active > STALE_AFTER else None


def filter_inactive(candidates: list[Candidate], now: datetime | None = None) -> list[Candidate]:
    """Drop archived projects and ones untouched for STALE_AFTER; unknown activity is kept."""
    now = now or datetime.now(UTC)
    return [c for c in candidates if not c.archived and not _untouched_since(c.last_active, now)]


def _stale_reason(ref: GitHubRepoRef, info: dict[str, Any], now: datetime) -> str | None:
    full_name = info.get("full_name")
    if full_name and full_name.lower() != f"{ref.owner}/{ref.repo}".lower():
        renamed = f"renamed to {full_name}"
        return f"{renamed}, archived" if info.get("archived") else renamed
    if info.get("archived"):
        return "archived"
    if pushed := _untouched_since(info.get("pushed_at"), now):
        return f"no push since {pushed.date().isoformat()}"
    return None


def find_stale(
    repo_refs: list[GitHubRepoRef],
    repo_infos: dict[str, dict[str, Any]],
    now: datetime | None = None,
) -> list[StaleEntry]:
    now = now or datetime.now(UTC)
    stale = []
    for ref in repo_refs:
        info = repo_infos.get(ref.url, {})
        reason = _stale_reason(ref, info, now)
        if reason:
            stale.append(
                StaleEntry(
                    name=ref.entry_name,
                    url=ref.url,
                    reason=reason,
                    archived=bool(info.get("archived")),
                )
            )
    return stale


def _render_candidate_group(
    heading: str, candidates: list[Candidate], empty_message: str
) -> list[str]:
    lines = [f"### {heading}", ""]
    if candidates:
        by_source: dict[str, list[Candidate]] = {}
        for c in candidates:
            by_source.setdefault(c.source, []).append(c)
        for source, items in sorted(by_source.items()):
            lines.append(f"#### {source}")
            lines.append("")
            for c in sorted(items, key=lambda c: c.name.lower()):
                desc = f" — {c.description}" if c.description else ""
                lines.append(f"- [{c.name}]({c.url}){desc}")
            lines.append("")
    else:
        lines.append(empty_message)
        lines.append("")
    return lines


def render_report(
    new_candidates: list[Candidate],
    outstanding_candidates: list[Candidate],
    stale_entries: list[StaleEntry],
    failed_sources: list[str] | None = None,
) -> str:
    lines = ["## Discovery report", ""]
    if failed_sources:
        lines.append(f"> ⚠️ Sources unavailable this run: {', '.join(failed_sources)}")
        lines.append("")
    if archived := [f"[{s.name}]({s.url})" for s in stale_entries if s.archived]:
        lines.append(f"> ⚠️ Listed but now archived: {', '.join(archived)}")
        lines.append("")

    lines.extend(_render_candidate_group("New candidates", new_candidates, "None since last run."))
    lines.extend(
        _render_candidate_group(
            "Still outstanding (missing, not yet triaged)",
            outstanding_candidates,
            "Nothing outstanding.",
        )
    )

    lines.append("### Possibly stale, consider removing")
    lines.append("")
    if stale_entries:
        for s in stale_entries:
            lines.append(f"- [{s.name}]({s.url}) — {s.reason}")
    else:
        lines.append("No existing entries flagged as stale this run.")
    lines.append("")

    return "\n".join(lines)


async def fetch_all_sources(
    client: httpx2.AsyncClient,
    fetchers: dict[str, Callable[[httpx2.AsyncClient], Awaitable[list[Candidate]]]],
) -> tuple[list[Candidate], list[str]]:
    """Fetch every source concurrently; a failing source is reported, not fatal."""
    results = await asyncio.gather(*(f(client) for f in fetchers.values()), return_exceptions=True)
    candidates: list[Candidate] = []
    failed: list[str] = []
    for name, result in zip(fetchers, results, strict=True):
        if isinstance(result, BaseException):
            print(f"warning: {name} failed: {result!r}", file=sys.stderr)
            failed.append(name)
        else:
            candidates.extend(result)
    return candidates, failed


async def run(
    entries_path: Path = DEFAULT_ENTRIES_PATH,
    snapshot_path: Path = DEFAULT_CANDIDATES_SNAPSHOT_PATH,
    ignored_path: Path = DEFAULT_IGNORED_PATH,
    repo_infos: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, bool]:
    """Returns (report_text, has_findings)."""
    data = load_entries(entries_path)
    excluded_urls = all_urls(data) | load_ignored_urls(ignored_path)
    previous_snapshot_urls = load_url_snapshot(snapshot_path)

    async with new_client() as client, GitHubClient() as github:
        fetched, failed_sources = await fetch_all_sources(
            client,
            {
                "github": lambda _client: fetch_github_candidates(github),
                "gitlab": fetch_gitlab_candidates,
                "codeberg": fetch_codeberg_candidates,
                "crates": fetch_crates_candidates,
            },
        )
        all_candidates = filter_low_signal(fetched)

        missing = filter_missing(all_candidates, excluded_urls)
        missing = filter_inactive(await with_github_activity(github, missing))
        new_candidates, outstanding_candidates = split_new_vs_outstanding(
            missing, previous_snapshot_urls
        )
        save_url_snapshot(
            next_snapshot_urls(
                {c.url for c in missing},
                previous_snapshot_urls,
                excluded_urls,
                failed_sources,
            ),
            snapshot_path,
        )

        repo_refs = github_repos(data)
        if repo_infos is None:
            repo_infos = await fetch_repo_infos(github, repo_refs)
        stale_entries = find_stale(repo_refs, repo_infos)

    report = render_report(new_candidates, outstanding_candidates, stale_entries, failed_sources)
    has_findings = bool(new_candidates or outstanding_candidates or stale_entries or failed_sources)
    return report, has_findings
