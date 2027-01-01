"""Load data/entries.yaml, the source of record for README.md."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_ENTRIES_PATH = Path(__file__).resolve().parents[2] / "data" / "entries.yaml"

GITHUB_REPO_RE = re.compile(r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/?$")


@dataclass(frozen=True)
class GitHubRepoRef:
    owner: str
    repo: str
    url: str
    entry_name: str


def load_entries(path: Path = DEFAULT_ENTRIES_PATH) -> dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def all_entries(data: Any) -> list[dict[str, Any]]:
    """Every entry in the tree, however deeply its section is nested."""
    if isinstance(data, dict):
        return [entry for value in data.values() for entry in all_entries(value)]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict) and "url" in item]
    return []


def all_urls(data: dict[str, Any]) -> set[str]:
    return {entry["url"] for entry in all_entries(data)}


def github_repo_ref(url: str, name: str) -> GitHubRepoRef | None:
    """A reference to `url`'s repo, or None unless it is a bare GitHub repo (owner/repo)."""
    match = GITHUB_REPO_RE.match(url)
    if not match:
        return None
    return GitHubRepoRef(owner=match["owner"], repo=match["repo"], url=url, entry_name=name)


def github_repos(data: dict[str, Any]) -> list[GitHubRepoRef]:
    """Every entry whose URL is a bare GitHub repo (owner/repo)."""
    refs = (github_repo_ref(entry["url"], entry["name"]) for entry in all_entries(data))
    return [ref for ref in refs if ref]
