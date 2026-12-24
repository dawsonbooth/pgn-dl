"""Fakes for the IgniteChess tests.

Pages are invented in the live shape, never captured: prerendered HTML with the
page's data as JSON in a script tag.
"""

from __future__ import annotations

import io
from collections.abc import Mapping

import chess.pgn

from pgn_dl.core.fetch import FetchError

ROOT = "https://ignitechess.com"


def page(*parts: str) -> str:
    return (
        '<!DOCTYPE html><html lang="en"><head>'
        '<script type="application/ld+json">{"@type":"WebPage"}</script></head>'
        f'<body><div id="root"><main>{"".join(parts)}</main></div>'
        '<script type="module" src="/assets/index-AAAA0001.js"></script></body></html>'
    )


class SiteFetcher:
    """Serves the site's pages by URL, recording each request."""

    def __init__(self, pages: Mapping[str, str]) -> None:
        self.pages = dict(pages)
        self.urls: list[str] = []

    async def get_text(self, url: str, *, headers: Mapping[str, str]) -> str:
        self.urls.append(url)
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
