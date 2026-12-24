"""The API client: its requests, with and without a token, and its errors."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.sources.chessmind.client import Client

from .conftest import API, ApiFetcher

TOKEN = "STUB.TOKEN.DO-NOT-LEAK"
COURSE = {"book": {"title": "Italian Game"}}


async def test_a_visitor_sends_no_token() -> None:
    fetcher = ApiFetcher({"simple_books/italian-game/": COURSE})
    assert await Client(fetcher, token=None).course("italian-game") == COURSE
    assert fetcher.requests == [
        (f"{API}/simple_books/italian-game/", {"Accept": "application/json"})
    ]


async def test_the_token_is_sent_bare_as_the_app_sends_it() -> None:
    fetcher = ApiFetcher({"simple_books/italian-game/": COURSE})
    await Client(fetcher, token=TOKEN).course("italian-game")
    [(_, headers)] = fetcher.requests
    assert headers["Authorization"] == TOKEN


async def test_a_failed_request_is_not_an_unknown_target() -> None:
    class Down(ApiFetcher):
        async def get_text(self, url, *, headers):
            raise FetchError("failed: 500", status=500)

    with pytest.raises(FetchError, match="failed: 500") as exc:
        await Client(Down({}), token=None).course("italian-game")
    assert not isinstance(exc.value, UnknownTarget)


@pytest.mark.parametrize("body", ["<html>Sign in</html>", '["Sign in"]'])
async def test_a_body_that_is_not_an_object_fails_without_the_body(body: str) -> None:
    client = Client(ApiFetcher({"simple_books/italian-game/": body}), token=TOKEN)
    with pytest.raises(FetchError, match="JSON") as exc:
        await client.course("italian-game")
    assert "Sign in" not in str(exc.value) and TOKEN not in str(exc.value)
