import httpx2
import pytest
from asyncgh import GhError

from awesome_jj_tools.http import (
    gh_repo_info,
    gh_search_repos,
    new_client,
    reddit_access_token,
)


def _mock_client(handler) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(transport=httpx2.MockTransport(handler))


def _search_item(name: str) -> dict:
    return {
        "full_name": f"x/{name}",
        "html_url": f"https://github.com/x/{name}",
        "description": "desc",
        "pushed_at": "2026-01-01T00:00:00Z",
        "created_at": "2025-01-01T00:00:00Z",
        "stargazers_count": 42,
    }


async def test_gh_search_repos_maps_rest_api_fields_to_expected_names(github, serve):
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert request.url.host == "api.github.com"
        assert request.url.path == "/search/repositories"
        assert request.url.params["q"] == "topic:jujutsu"
        assert request.headers["Authorization"] == "Bearer t"
        return httpx2.Response(
            200, json={"incomplete_results": False, "items": [_search_item("a")]}
        )

    serve(handler)
    assert await gh_search_repos(github, "jujutsu") == [
        {
            "fullName": "x/a",
            "url": "https://github.com/x/a",
            "description": "desc",
            "pushedAt": "2026-01-01T00:00:00Z",
            "createdAt": "2025-01-01T00:00:00Z",
            "stargazersCount": 42,
        }
    ]


async def test_gh_search_repos_reads_every_page(github, serve):
    def handler(request: httpx2.Request) -> httpx2.Response:
        page = int(request.url.params.get("page", 1))
        assert request.url.params["per_page"] == "100"
        links = [
            f'<{request.url.copy_set_param("page", n)}>; rel="{rel}"'
            for rel, n in (("next", page + 1), ("last", 3))
            if page < 3
        ]
        return httpx2.Response(
            200,
            headers={"Link": ", ".join(links)},
            json={"incomplete_results": False, "items": [_search_item(f"p{page}")]},
        )

    serve(handler)
    result = await gh_search_repos(github, "jujutsu")
    assert [r["fullName"] for r in result] == ["x/p1", "x/p2", "x/p3"]


async def test_gh_search_repos_refuses_incomplete_results(github, serve):
    serve(lambda _: httpx2.Response(200, json={"incomplete_results": True, "items": []}))
    with pytest.raises(GhError, match="incomplete"):
        await gh_search_repos(github, "jujutsu")


async def test_gh_repo_info_sends_authenticated_request(github, serve):
    def handler(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == "https://api.github.com/repos/owner/repo"
        assert request.headers["Authorization"] == "Bearer t"
        return httpx2.Response(200, json={"archived": False})

    serve(handler)
    assert await gh_repo_info(github, "owner", "repo") == {"archived": False}


async def test_gh_repo_info_follows_a_rename(github, serve):
    def handler(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/repos/old/name":
            return httpx2.Response(
                301, headers={"Location": "https://api.github.com/repositories/1"}
            )
        return httpx2.Response(200, json={"full_name": "new/name"})

    serve(handler)
    assert await gh_repo_info(github, "old", "name") == {"full_name": "new/name"}


async def test_reddit_access_token_sends_basic_auth_and_returns_token():
    seen_requests = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen_requests.append(request)
        return httpx2.Response(200, json={"access_token": "reddit-token", "expires_in": 3600})

    async with _mock_client(handler) as client:
        token = await reddit_access_token(client, "client-id", "client-secret")

    assert token == "reddit-token"
    request = seen_requests[0]
    assert str(request.url) == "https://www.reddit.com/api/v1/access_token"
    assert request.headers["Authorization"].startswith("Basic ")
    assert request.content == b"grant_type=client_credentials"


def test_new_client_follows_redirects():
    assert new_client().follow_redirects is True
