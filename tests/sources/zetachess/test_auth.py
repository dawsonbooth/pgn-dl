"""ZetaChess sign-in: the session cookie, saved once the app has signed in.

Storage invariants are the credential store's, tested in
tests/core/test_credentials.py.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

import pytest

import pgn_dl.core.browser as browser_module
from pgn_dl.core.fetch import FetchError
from pgn_dl.sources.zetachess import auth

from .conftest import SESSION


@pytest.fixture(autouse=True)
def _profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGN_DL_PROFILE", str(tmp_path))


@pytest.fixture(autouse=True)
def _no_real_sleep(fast_sign_in_poll: None) -> None:
    pass


def test_a_missing_session_says_how_to_sign_in() -> None:
    with pytest.raises(FetchError, match="run: pgn-dl login zetachess"):
        auth.session_cookie()


def test_a_saved_session_is_sent_as_the_site_s_cookie() -> None:
    auth.save_session(SESSION)
    assert auth.session_cookie() == f"zc.session={SESSION}"


def test_a_credential_without_a_session_is_refused_without_its_value() -> None:
    with pytest.raises(FetchError):
        auth.save_session("")
    path = auth.credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"cookie": "SECRET-VALUE"}', encoding="utf-8")
    with pytest.raises(FetchError, match="login zetachess") as exc:
        auth.session_cookie()
    assert "SECRET-VALUE" not in str(exc.value)


class Browser:
    """The sign-in window: a page at ``url`` and the cookies set for the site."""

    def __init__(self, url: str, cookies: list[dict[str, str]]) -> None:
        self.url = url
        self.cookies = cookies
        self.visited: list[str] = []
        self.asked: list[str] = []

    async def goto(self, url: str, **kwargs: object) -> None:
        self.visited.append(url)

    async def cookies_for(self, url: str) -> list[dict[str, str]]:
        self.asked.append(url)
        return self.cookies


class Context:
    def __init__(self, browser: Browser) -> None:
        self.browser = browser

    async def new_page(self) -> Browser:
        return self.browser

    async def cookies(self, url: str) -> list[dict[str, str]]:
        return await self.browser.cookies_for(url)


SIGNED_IN = [
    {"name": "zc_lang", "value": "en"},
    {"name": "zc.session", "value": SESSION},
]


@pytest.mark.parametrize(
    ("url", "cookies", "found"),
    [
        ("https://zetachess.com/", SIGNED_IN, {"session": SESSION}),
        # The app leaves its sign-in page for / only once the member is known;
        # a session cookie left from an earlier sign-in may no longer count.
        ("https://zetachess.com/giris?lang=en", SIGNED_IN, None),
        ("https://zetachess.com/", [{"name": "zc_lang", "value": "en"}], None),
        ("https://zetachess.com/", [{"name": "zc.session", "value": ""}], None),
        ("https://accounts.google.com/", SIGNED_IN, None),
    ],
)
async def test_probe(url: str, cookies: list[dict[str, str]], found: object) -> None:
    browser = Browser(url, cookies)
    assert await auth._probe(Context(browser), browser) == found


async def test_login_signs_in_at_the_sign_in_page_and_saves_the_session(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    browser = Browser("https://zetachess.com/", SIGNED_IN)

    @asynccontextmanager
    async def fake_browser_context(profile: Path, *, headless: bool):
        yield Context(browser)

    monkeypatch.setattr(browser_module, "browser_context", fake_browser_context)
    await auth.login()
    assert browser.visited == ["https://zetachess.com/giris?lang=en"]
    assert browser.asked == ["https://zetachess.com"]
    out = capsys.readouterr().out
    assert "Sign in to ZetaChess;" in out and SESSION not in out
    assert auth.session_cookie() == f"zc.session={SESSION}"
