"""ChessMind sign-in and the saved token.

Sign-in happens once, in a browser. The site keeps a token in one cookie and
the time it expires in another; login saves both, and downloads send the token
over plain HTTPS.

The API gives no error for a token it does not accept, only a visitor's answer,
so an expired token is refused here rather than sent.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ...core.credentials import CredentialStore
from ...core.fetch import FetchError

ROOT = "https://chessmind.ai"
LOGIN_URL = f"{ROOT}/login"


def _require(data: object) -> dict[str, Any]:
    token = data.get("token") if isinstance(data, dict) else None
    expires = data.get("expires") if isinstance(data, dict) else None
    if not (isinstance(token, str) and token and token.isascii()):
        raise FetchError("chessmind credentials carry no valid token")
    if not isinstance(expires, int | float):
        raise FetchError("chessmind credentials do not say when the token expires")
    return {"token": token, "expires": expires}


_store = CredentialStore("chessmind", validate=_require)


def credentials_path() -> Path:
    return _store.credentials_path()


def save_token(token: str, *, expires: float) -> None:
    """Save ``token``, which expires at the Unix time ``expires``."""
    _store.save({"token": token, "expires": expires})


def load_token() -> str:
    """The saved token, or a refusal ending in the login hint."""
    saved = _store.load()
    if saved["expires"] <= time.time():
        raise FetchError(f"the chessmind session has expired; {_store.login_hint}")
    return saved["token"]


def saved_token() -> str | None:
    """The saved token, or None when no one has logged in.

    For the downloads that work without one.
    """
    if not credentials_path().exists():
        return None
    return load_token()


async def _probe(ctx: Any, page: Any) -> dict[str, Any] | None:
    """The token and when it expires, once the app has signed in, or None so far."""
    url = urlsplit(str(page.url))
    if url.hostname != "chessmind.ai" or url.path == "/login":
        return None
    cookies = {c.get("name"): c.get("value") for c in await ctx.cookies(ROOT)}
    token, expiration = cookies.get("Token"), cookies.get("Expiration")
    if not token or not expiration:
        return None
    return {"token": token, "expires": int(expiration) / 1000}


async def login() -> None:
    """Open a browser for the user to sign in, then save the token."""
    await _store.sign_in(login_url=LOGIN_URL, probe=_probe, display_name="ChessMind")
