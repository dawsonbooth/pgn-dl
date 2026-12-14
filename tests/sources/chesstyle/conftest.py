"""Fakes for the Chesstyle tests.

The site is invented in the live shape, never captured: the page naming the
entry script, the entry's list of chunks as Vite writes it, and in each test
file a miniature chunk in the live minified format. Nothing here reaches the
network.
"""

from __future__ import annotations

import io
from collections.abc import Mapping

import chess.pgn

from pgn_dl.core.fetch import FetchError

ROOT = "https://chesstyle.net"
PAGE = f"{ROOT}/learn/"
ENTRY = "/assets/index-ENTRY001.js"


def chunk_url(stem: str, digest: str = "CHUNK001") -> str:
    return f"{ROOT}/assets/{stem}-{digest}.js"


def entry_script(*chunks: str) -> str:
    """The entry script, listing ``chunks`` (``assets/<name>-<hash>.js``)."""
    listed = ",".join(f'"{chunk}"' for chunk in chunks)
    return (
        f"const __vite__mapDeps=(i,m=__vite__mapDeps,d=(m.f||(m.f=[{listed}])))"
        '=>i.map(i=>d[i]);import{r as e}from"./react-vendor-AAAA0001.js";'
    )


def site(stem: str, chunk: str) -> dict[str, str]:
    """The page, the entry script, and ``chunk`` as the one named ``stem``."""
    return {
        PAGE: (
            "<!doctype html><html><head><script async "
            'src="https://www.googletagmanager.com/gtag/js?id=G-TEST"></script>'
            f'<script type="module" crossorigin src="{ENTRY}"></script>'
            '</head><body><div id="root"></div></body></html>'
        ),
        ROOT + ENTRY: entry_script(
            "assets/react-vendor-AAAA0001.js",
            f"assets/{stem}-CHUNK001.js",
            "assets/chess-vendor-BBBB0002.js",
        ),
        chunk_url(stem): chunk,
    }


class SiteFetcher:
    """Serves the site's page and scripts by URL, recording each request."""

    def __init__(self, pages: Mapping[str, str]) -> None:
        self.pages = dict(pages)
        self.requests: list[tuple[str, dict[str, str]]] = []

    @property
    def urls(self) -> list[str]:
        return [url for url, _ in self.requests]

    async def get_text(self, url: str, *, headers: Mapping[str, str]) -> str:
        self.requests.append((url, dict(headers)))
        if url not in self.pages:
            raise FetchError(f"{url} failed: 404 (HTML page)", status=404)
        return self.pages[url]

    async def post_text(self, url, *, headers, body):  # pragma: no cover
        raise AssertionError("the site is only read")

    async def post_json(self, url, *, headers, json):  # pragma: no cover
        raise AssertionError("the site is only read")


def games(text: str) -> list[chess.pgn.Game]:
    """Every game in a PGN text, each read back without errors."""
    buf, found = io.StringIO(text), []
    while (game := chess.pgn.read_game(buf)) is not None:
        assert not game.errors, game.errors
        found.append(game)
    return found
