"""ChessMind sign-in: the token and its expiry, saved once the app signs in.

Storage invariants are the credential store's, tested in
tests/core/test_credentials.py.
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from pathlib import Path

import pytest

import pgn_dl.core.browser as browser_module
from pgn_dl.core.fetch import FetchError
from pgn_dl.sources.chessmind import auth

TOKEN = "STUB.TOKEN.DO-NOT-LEAK"


@pytest.fixture(autouse=True)
def _no_real_sleep(fast_sign_in_poll: None) -> None:
    pass


def test_no_token_is_saved_until_login() -> None:
    assert auth.saved_token() is None
    with pytest.raises(FetchError, match="run: pgn-dl login chessmind"):
        auth.load_token()


def test_a_saved_token_is_used_until_it_expires() -> None:
    auth.save_token(TOKEN, expires=time.time() + 60)
    assert auth.saved_token() == TOKEN
    auth.save_token(TOKEN, expires=time.time() - 60)
    with pytest.raises(FetchError, match="run: pgn-dl login chessmind") as exc:
        auth.saved_token()
    assert TOKEN not in str(exc.value)


@pytest.mark.parametrize(
    "saved",
    [
        '{"token": "SECRET"}',
        '{"expires": 4102444800}',
        '["SECRET"]',
        "SECRET",
        # A header must be ASCII; the error for one that is not includes its value.
        '{"token": "SECRET\u00e9", "expires": 4102444800}',
    ],
)
def test_an_unreadable_credential_is_refused_without_its_value(saved: str) -> None:
    path = auth.credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(saved, encoding="utf-8")
    with pytest.raises(FetchError, match="run: pgn-dl login chessmind") as exc:
        auth.load_token()
    assert "SECRET" not in str(exc.value)


class Browser:
    """The sign-in window: a page at ``url`` and the cookies set for the site."""

    def __init__(self, url: str, cookies: dict[str, str]) -> None:
        self.url = url
        self._cookies = [{"name": k, "value": v} for k, v in cookies.items()]
        self.visited: list[str] = []
        self.asked: list[str] = []

    async def new_page(self) -> Browser:
        return self

    async def goto(self, url: str, **kwargs: object) -> None:
        self.visited.append(url)

    async def cookies(self, url: str) -> list[dict[str, str]]:
        self.asked.append(url)
        return self._cookies


#: The app writes the expiry in milliseconds: this is 2100-01-01.
SIGNED_IN = {"Token": TOKEN, "Expiration": "4102444800123"}


@pytest.mark.parametrize(
    ("url", "cookies", "found"),
    [
        (
            "https://chessmind.ai/openings",
            SIGNED_IN,
            {"token": TOKEN, "expires": 4102444800.123},
        ),
        # The app leaves its sign-in page once signed in, so a token found on it
        # is from an earlier sign-in.
        ("https://chessmind.ai/login", SIGNED_IN, None),
        ("https://chessmind.ai/", {"Token": TOKEN}, None),
        ("https://chessmind.ai/", {"Expiration": "4102444800123"}, None),
        ("https://accounts.google.com/", SIGNED_IN, None),
    ],
)
async def test_probe(url: str, cookies: dict[str, str], found: object) -> None:
    browser = Browser(url, cookies)
    assert await auth._probe(browser, browser) == found


async def test_login_signs_in_at_the_sign_in_page_and_saves_the_token(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    browser = Browser("https://chessmind.ai/", SIGNED_IN)

    @asynccontextmanager
    async def fake_browser_context(profile: Path, *, headless: bool):
        yield browser

    monkeypatch.setattr(browser_module, "browser_context", fake_browser_context)
    await auth.login()
    assert browser.visited == ["https://chessmind.ai/login"]
    assert browser.asked == ["https://chessmind.ai"]
    out = capsys.readouterr().out
    assert "Sign in to ChessMind;" in out and TOKEN not in out
    assert auth.load_token() == TOKEN
