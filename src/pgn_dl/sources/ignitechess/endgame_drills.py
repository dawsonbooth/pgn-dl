"""IgniteChess's Endgame Drills (ignitechess.com/endgames/drills).

The drills are positions to win or draw against Stockfish, in five categories
(basic mates, then pawn, bishop, knight and rook endgames). A category has one or
more sections, such as "Lucena Position" and "Philidor Position", and a guide. Its
page has the drills in JSON, but the guide only in the HTML.

Each category is one file with a game per drill. The site gives no solutions, so
a game is the position and its goal, without moves. ``Round`` is the section's
place in the category, then the drill's place in the section. The first game opens
with the category's description and guide. A section's description opens its first
drill, under the section's title.
"""

from __future__ import annotations

import re
from html import unescape
from typing import Any

from ...core.extractor import Extractor, WholeSection
from ...core.fetch import Fetcher, FetchError, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef
from ...core.paths import slugify
from .pages import HOST, ROOT, SLUG, embedded, match_target, under
from .pgn import Game, game_pgn

COLLECTION_NAME = "Endgame Drills"
DRILLS = f"{ROOT}/endgames/drills"

#: The drills page, a category page, a drill page, or a bare category slug.
_TARGET = re.compile(
    rf"^(?:{HOST}/endgames/drills(?:/(?P<category>{SLUG})(?:/play/[^/]+)?)?/?"
    rf"|(?P<bare>{SLUG}))$",
    re.IGNORECASE,
)
#: How a drill's page words its goal.
_GOALS = {"checkmate": "Objective: Win.", "draw": "Hold the draw."}
_LINK = re.compile(rf'href="/endgames/drills/({SLUG})"')
_GUIDE = re.compile(
    r'<section\b[^>]*\baria-labelledby="category-study-guide"[^>]*>(.*?)</section>',
    re.DOTALL,
)
_TAG = re.compile(r"(</?\w*)[^>]*>")
#: What the guide's tags become in a comment. Any other tag is dropped.
_BREAKS = {"<li": "- ", "</li": "\n", "</ul": "\n", "</h2": "\n\n", "</p": "\n\n"}


def category_from(target: str) -> str:
    """The category a target names, by its URL, a drill's URL or its slug."""
    m = match_target(_TARGET, target, "drill category")
    category = m["category"] or m["bare"]
    if category is None:
        raise WholeSection(
            f"{target!r} is all of the Endgame Drills; give one category's URL or slug"
        )
    return category.lower()


def _guide(html: str, url: str) -> str:
    """The guide on a category's page."""
    m = _GUIDE.search(html)
    if m is None:
        raise FetchError(f"found no guide on {url}; the site has changed")
    text = _TAG.sub(lambda tag: _BREAKS.get(tag[1], ""), m[1])
    return unescape(text).strip()


def category_pgn(category: dict[str, Any], guide: str) -> str:
    games = []
    leading = [category["shortDescription"], guide]
    for s, section in enumerate(category["sections"], start=1):
        if section["shortDescription"]:
            leading += [section["title"], section["shortDescription"]]
        for d, drill in enumerate(section["drills"], start=1):
            subject = f"IgniteChess drill category {category['slug']!r} drill {s}.{d}"
            headers = {
                "Event": category["title"],
                "Round": f"{s}.{d}",
                "IgniteChessSlug": category["slug"],
            }
            leading.append(_GOALS[drill["target"]])
            game = Game(drill["fen"], leading)
            games.append(game_pgn(game, section["title"], headers, subject))
            leading = []
    return "\n\n".join(games)


class EndgameDrillsExtractor(Extractor[None]):
    """One category of the Endgame Drills."""

    key = "ignitechess:endgame-drills"
    url_patterns = under("endgames/drills")

    def __init__(self, target: str) -> None:
        super().__init__()
        self.category = category_from(target)

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], None]:
        listed = _LINK.findall(await fetcher.get_text(DRILLS, headers={}))
        if not listed:
            raise FetchError(f"found no category on {DRILLS}; the site has changed")
        refs = [
            ItemRef(id=slug, path=(f"{n:02d}-{slugify(slug)}",))
            for n, slug in enumerate(dict.fromkeys(listed), start=1)
            if slug == self.category
        ]
        if not refs:
            raise UnknownTarget(f"IgniteChess has no drill category {self.category!r}")
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        return collection, refs, None

    async def _fetch(self, context: None, fetcher: Fetcher, ref: ItemRef) -> GameItem:
        url = f"{DRILLS}/{ref.id}"
        html = await fetcher.get_text(url, headers={})
        category = embedded(html, "endgame-drill-public-data", url)
        return GameItem(pgn=category_pgn(category, _guide(html, url)))
