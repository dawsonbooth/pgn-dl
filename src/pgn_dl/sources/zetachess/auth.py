"""ZetaChess sign-in and the saved session.

The site signs a member in with a cookie, ``zc.session``, which the app never
reads itself. Sign-in happens once, in a browser. Once the server has said who
the member is, the app leaves its sign-in page for ``/``; login waits for
that, then saves the cookie. Downloads send it over plain HTTPS. How long it
lasts is not known; when the site stops taking it, the API answers 401 and
signing in again replaces it.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ...core.credentials import CredentialStore
from ...core.fetch import FetchError

ROOT = "https://zetachess.com"
COOKIE = "zc.session"
#: The sign-in page, in English (the app keeps the language it is opened in).
LOGIN_URL = f"{ROOT}/giris?lang=en"


def _require(data: object) -> dict[str, str]:
    session = data.get("session") if isinstance(data, dict) else None
    if not isinstance(session, str) or not session:
        raise FetchError("zetachess credentials carry no session")
    return {"session": session}


_store = CredentialStore("zetachess", validate=_require)


def credentials_path() -> Path:
    return _store.credentials_path()


def save_session(session: str) -> None:
    _store.save({"session": session})


def session_cookie() -> str:
    """The saved session as a ``Cookie`` header's entry."""
    return f"{COOKIE}={_store.load()['session']}"


async def _probe(ctx: Any, page: Any) -> dict[str, str] | None:
    """The session, once the app has signed in, or None so far."""
    url = urlsplit(str(page.url))
    if url.hostname != "zetachess.com" or url.path != "/":
        return None
    for cookie in await ctx.cookies(ROOT):
        if cookie.get("name") == COOKIE and cookie.get("value"):
            return {"session": str(cookie["value"])}
    return None


async def login() -> None:
    """Open a browser for the user to sign in, then save the session."""
    await _store.sign_in(login_url=LOGIN_URL, probe=_probe, display_name="ZetaChess")
