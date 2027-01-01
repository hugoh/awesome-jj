"""Async HTTP helpers for the discovery sweeps, isolated here so tests mock one place.

GitHub API calls take an asyncgh.GitHubClient, which authenticates, retries and
waits out secondary rate limits. Every other host takes the plain client from
new_client(), which never holds the GitHub token.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

import httpx2
from asyncgh import GitHubClient

USER_AGENT = "awesome-jj-tools (https://github.com/hugoh/awesome-jj)"
REDDIT_TOKEN_URL = "https://www.reddit.com/api/v1/access_token"

# Keep well under GitHub's secondary (abuse-detection) rate limit, which
# throttles bursts of concurrent requests independently of the 5000/hr quota.
MAX_CONCURRENCY = 8


def new_client() -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        limits=httpx2.Limits(
            max_connections=MAX_CONCURRENCY, max_keepalive_connections=MAX_CONCURRENCY
        ),
        timeout=30,
        follow_redirects=True,
    )


async def parallel_map[T, R](
    fn: Callable[[T], Awaitable[R]],
    items: Iterable[T],
    max_concurrency: int = MAX_CONCURRENCY,
) -> list[R]:
    """Await fn(item) for every item concurrently, preserving input order in the result.

    For GitHub API calls this is the only cap keeping a sweep under the
    abuse-detection rate limit: asyncgh's client doesn't limit connections.
    """
    semaphore = asyncio.Semaphore(max_concurrency)

    async def run_one(item: T) -> R:
        async with semaphore:
            return await fn(item)

    return await asyncio.gather(*(run_one(item) for item in items))


async def get_json(
    client: httpx2.AsyncClient,
    url: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Any:
    response = await client.get(url, params=params, headers=headers)
    response.raise_for_status()
    return response.json()


async def get_text(client: httpx2.AsyncClient, url: str) -> str:
    response = await client.get(url)
    response.raise_for_status()
    return response.text


async def gh_search_repos(client: GitHubClient, topic: str) -> list[dict[str, Any]]:
    """Every repo tagged with `topic`, raising GhError rather than returning a partial list.

    Uses the field names of `gh search repos --json=...`.
    """
    items = await client.paginated(
        "GET",
        "/search/repositories",
        params={"q": f"topic:{topic}", "per_page": 100},
        key="items",
    )
    return [
        {
            "fullName": item["full_name"],
            "url": item["html_url"],
            "description": item["description"],
            "stargazersCount": item["stargazers_count"],
            "archived": item["archived"],
            "pushedAt": item["pushed_at"],
        }
        for item in items
    ]


async def gh_repo_info(client: GitHubClient, owner: str, repo: str) -> dict[str, Any]:
    return await client.api_json("GET", f"/repos/{owner}/{repo}")


async def reddit_access_token(
    client: httpx2.AsyncClient, client_id: str, client_secret: str
) -> str:
    """Client-credentials OAuth token for oauth.reddit.com — Reddit blocks anonymous
    requests to www.reddit.com's public JSON endpoints from datacenter IPs (like CI
    runners) outright, so the unauthenticated path isn't a fallback, just broken there.
    """
    response = await client.post(
        REDDIT_TOKEN_URL,
        data={"grant_type": "client_credentials"},
        auth=(client_id, client_secret),
        headers={"User-Agent": USER_AGENT},
    )
    response.raise_for_status()
    return response.json()["access_token"]
