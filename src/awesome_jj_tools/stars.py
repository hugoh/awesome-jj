"""Snapshot star counts for listed repos and report notable relative growth."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from asyncgh import GitHubClient

from awesome_jj_tools.discover import fetch_repo_infos
from awesome_jj_tools.entries import DEFAULT_ENTRIES_PATH, GitHubRepoRef, github_repos, load_entries

DEFAULT_STARS_SNAPSHOT_PATH = DEFAULT_ENTRIES_PATH.parent / "stars-snapshot.json"

GROWTH_THRESHOLD = 0.15


@dataclass(frozen=True)
class StarMover:
    name: str
    url: str
    previous: int
    current: int

    @property
    def relative_growth(self) -> float:
        if self.previous == 0:
            return float("inf") if self.current > 0 else 0.0
        return (self.current - self.previous) / self.previous


def load_snapshot(path: Path = DEFAULT_STARS_SNAPSHOT_PATH) -> dict[str, int]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_snapshot(data: dict[str, int], path: Path = DEFAULT_STARS_SNAPSHOT_PATH) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def current_stars(
    repo_refs: list[GitHubRepoRef],
    repo_infos: dict[str, dict[str, Any]],
    previous: dict[str, int],
) -> dict[str, int]:
    """Star count by URL; a repo that couldn't be looked up keeps its previous count."""
    counts = {url: info["stargazers_count"] for url, info in repo_infos.items()}
    known = previous | counts
    return {ref.url: known[ref.url] for ref in repo_refs if ref.url in known}


def compute_movers(
    repo_refs: list[GitHubRepoRef],
    previous: dict[str, int],
    current: dict[str, int],
    threshold: float = GROWTH_THRESHOLD,
) -> list[StarMover]:
    name_by_url = {ref.url: ref.entry_name for ref in repo_refs}
    movers = []
    for url, current_count in current.items():
        previous_count = previous.get(url)
        if previous_count is None:
            continue  # first time we've seen this repo; nothing to compare against yet
        mover = StarMover(
            name=name_by_url.get(url, url), url=url, previous=previous_count, current=current_count
        )
        if mover.relative_growth >= threshold:
            movers.append(mover)
    return sorted(movers, key=lambda m: m.relative_growth, reverse=True)


def render_report(movers: list[StarMover]) -> str:
    lines = ["### Star movers", ""]
    if not movers:
        lines.append("No repos crossed the growth threshold this run.")
        return "\n".join(lines)

    for m in movers:
        growth_pct = "∞" if m.relative_growth == float("inf") else f"{m.relative_growth:.0%}"
        lines.append(f"- **{m.name}**: {m.previous} → {m.current} stars ({growth_pct})")
    return "\n".join(lines)


async def run(
    entries_path: Path = DEFAULT_ENTRIES_PATH,
    snapshot_path: Path = DEFAULT_STARS_SNAPSHOT_PATH,
    repo_infos: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, bool]:
    """Returns (report_text, has_findings)."""
    data = load_entries(entries_path)
    repo_refs = github_repos(data)
    previous = load_snapshot(snapshot_path)

    if repo_infos is None:
        async with GitHubClient() as client:
            repo_infos = await fetch_repo_infos(client, repo_refs)
    current = current_stars(repo_refs, repo_infos, previous)

    movers = compute_movers(repo_refs, previous, current)
    save_snapshot(current, snapshot_path)
    return render_report(movers), bool(movers)
