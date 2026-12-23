import httpx2
import pytest
from asyncgh import GitHubClient


@pytest.fixture
async def client():
    """An unused-but-real AsyncClient, for functions that only pass it through to a fake fetcher."""
    async with httpx2.AsyncClient() as c:
        yield c


@pytest.fixture
async def github():
    """A real GitHub client that fails at once instead of retrying; pair it with `serve`."""
    async with GitHubClient(token="t", max_retries=0) as c:
        yield c


@pytest.fixture
def serve(monkeypatch):
    """Answer every client's requests from a handler instead of the network."""

    def install(handler):
        async def handle(_transport, request):
            return handler(request)

        monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle)

    return install
