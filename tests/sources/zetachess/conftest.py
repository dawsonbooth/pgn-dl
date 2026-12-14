"""Fakes for the ZetaChess tests.

The site is invented in the live shape, never captured: the shell naming the
entry script; an entry script in the live minified format, with React's code
and the app's own around the values (some of them under names React's code
uses too); the English chunk the entry names; and the API's answers. ``js``
writes Python values the way the build writes its literals (backtick strings,
``!0``, unquoted keys), so a test states the data it is about and stays
readable; ``Raw`` is code written as is. Text and positions are invented.
Nothing here reaches the network.
"""

from __future__ import annotations

import io
import json
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import chess.pgn
import pytest

from pgn_dl.core.fetch import FetchError
from pgn_dl.sources.zetachess import auth

ROOT = "https://zetachess.com"
SHELL = f"{ROOT}/giris"
ENTRY = "/assets/index-ENTRY001.js"
ENGLISH = "/assets/en-ENGL0001.js"

#: Invented: nothing here is a credential.
SESSION = "CfDJ8-DUMMY-SESSION-DO-NOT-LEAK"
COOKIE = f"zc_lang=en; zc.session={SESSION}"

#: ``/api/me`` for a Premium member with a Chess.com and a Lichess account.
MEMBER = {
    "name": "Test",
    "premium": True,
    "pro": False,
    "adFree": True,
    "accounts": [
        {"platform": "chesscom", "username": "tester", "displayName": "T"},
        {"platform": "lichess", "username": "tester2", "displayName": None},
    ],
    "counterexample": False,
}
FREE_MEMBER = MEMBER | {"premium": False, "adFree": False}


class Raw(str):
    """Code written into the script as is."""


_IDENTIFIER = re.compile(r"(?:[^\W\d]|\$)[\w$]*\Z")


def js(value: object) -> str:
    """``value`` as the build writes a literal."""
    if isinstance(value, Raw):
        return str(value)
    if value is True:
        return "!0"
    if value is False:
        return "!1"
    if value is None:
        return "void 0"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${")
        return f"`{escaped}`"
    if isinstance(value, list | tuple):
        return "[" + ",".join(js(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ",".join(f"{key(k)}:{js(v)}" for k, v in value.items()) + "}"
    raise TypeError(f"no literal for {value!r}")


def key(name: str) -> str:
    """An object key as the build writes it: bare where it can be."""
    return name if _IDENTIFIER.match(name) else json.dumps(name, ensure_ascii=False)


#: React's internals, under names the app's values reuse elsewhere.
_REACT = (
    "var Bc={dehydrated:null,treeContext:null,retryLane:0,hydrationErrors:null},"
    "vf=null,yf=null,bf=!1;function Df(e,t){for(var n=0;n<e.length;n++)t(e[n])}"
)
_LOADER = (
    'const k=Object.assign({"./locales/es.json":()=>_(()=>import(`./es-SPAN0001.js`),[]),'
    '"./locales/en.json":()=>_(()=>import(`./en-ENGL0001.js`),[])});'
    "var M=e=>w===`tr`||!!T[e],N=/ \\[[^\\]]+\\]$/;"
    "function P(e,t){let n=e.replace(N,``);if(w!==`tr`){let t=T[e];t&&(n=t)}return n}"
)


def entry_script(*declarations: str) -> str:
    """The entry script, with ``declarations`` (``name=value``) among its code."""
    values = "".join(f"var {declaration};" for declaration in declarations)
    return f"{_REACT}{_LOADER}{values}export{{P as t}};"


def phrases(table: Mapping[str, str]) -> str:
    """A declaration in which the app says each of ``table``'s keys."""
    return "Ph=[" + ",".join(f"P({js(text)})" for text in table) + "]"


def english_chunk(table: Mapping[str, str]) -> str:
    """The English chunk: ``table`` as its default export.

    As the build writes it, a translation used more than once is a variable
    of its own that the table names, and some keys are bare names.
    """
    first = next(iter(table.values()), "")
    entries = ",".join(
        f"{key(tr)}:ee" if en == first else f"{key(tr)}:{js(en)}"
        for tr, en in table.items()
    )
    return (
        f"var ee={js(first)},te=`Your name`,ya={{{entries}}};"
        "export{te as Adın,ya as default,ee as İzlendi};"
    )


def site(
    declarations: Sequence[str],
    english: Mapping[str, str] | None = None,
    api: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The shell, the entry script, its English chunk and the API, by URL."""
    pages: dict[str, Any] = {
        SHELL: (
            '<!doctype html><html lang="tr"><head><meta charset="UTF-8" />'
            '<link rel="icon" href="/favicon.svg" />'
            f'<script type="module" crossorigin src="{ENTRY}"></script>'
            '<link rel="stylesheet" crossorigin href="/assets/index-STYLE001.css">'
            '</head><body><div id="root"></div></body></html>'
        ),
        ROOT + ENTRY: entry_script(*declarations, phrases(english or {})),
        ROOT + ENGLISH: english_chunk(english or {}),
        f"{ROOT}/api/me": MEMBER,
    }
    pages.update({f"{ROOT}{path}": value for path, value in (api or {}).items()})
    return pages


class Status:
    """An API answer that fails with ``code``."""

    def __init__(self, code: int) -> None:
        self.code = code


class SiteFetcher:
    """Serves the site and its API by URL, recording each request."""

    def __init__(self, pages: Mapping[str, Any]) -> None:
        self.pages = dict(pages)
        self.requests: list[tuple[str, dict[str, str]]] = []

    @property
    def urls(self) -> list[str]:
        return [url for url, _ in self.requests]

    async def get_text(self, url: str, *, headers: Mapping[str, str]) -> str:
        self.requests.append((url, dict(headers)))
        page = self.pages.get(url)
        if page is None:
            raise FetchError(f"{url} failed: 404 (HTML page)", status=404)
        if isinstance(page, Status):
            raise FetchError(
                f"{url} failed: {page.code} (empty body)", status=page.code
            )
        return page if isinstance(page, str) else json.dumps(page)

    async def post_text(self, url, *, headers, body):  # pragma: no cover
        raise AssertionError("the site is only read")

    async def post_json(self, url, *, headers, json):  # pragma: no cover
        raise AssertionError("the site is only read")


def games(text: str | None) -> list[chess.pgn.Game]:
    """Every game in a PGN text, each read back without errors."""
    assert text is not None
    buf, found = io.StringIO(text), []
    while (game := chess.pgn.read_game(buf)) is not None:
        assert not game.errors, game.errors
        found.append(game)
    return found


def comments(game: chess.pgn.Game) -> list[str]:
    """The game's comment, then each mainline move's, as python-chess reads them."""
    return [game.comment, *(node.comment for node in game.mainline())]


@pytest.fixture
def signed_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A saved session in a profile of the test's own."""
    monkeypatch.setenv("PGN_DL_PROFILE", str(tmp_path))
    auth.save_session(SESSION)
