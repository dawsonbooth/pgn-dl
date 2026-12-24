"""IgniteChess's Endgame Course (ignitechess.com/endgame-course).

The course is a set of written lessons in rating bands (0-500, 500-1000 and
1000-1200). A lesson is a series of blocks: text, lists, boards to step through
with comments on the moves, diagrams, positions to play out against Stockfish, a
quiz and an FAQ. Every page of the course has all its bands and lessons in JSON,
but only a lesson's own page has its blocks.

Each lesson is one file, in a directory per band, with a game for each board,
diagram and practice position. Only the boards have moves: the site gives no
solution to a practice position. The first game starts with the band's title and
introduction, then the lesson's subtitle, description and opening text. After
that, a text section and any text after it open the next game, and other text goes
at the end of the game it follows.
"""

from __future__ import annotations

import re
from typing import Any

from ...core.extractor import Extractor, WholeSection
from ...core.fetch import Fetcher, FetchError, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef
from ...core.paths import slugify
from .pages import HOST, ROOT, SLUG, embedded, match_target, under
from .pgn import Game, game_pgn

COLLECTION_NAME = "Endgame Course"
COURSE = f"{ROOT}/endgame-course"

#: The course page, a band page, a lesson page, or a bare lesson slug.
_TARGET = re.compile(
    rf"^(?:{HOST}/endgame-course(?:/(?P<band>{SLUG})(?:/(?P<lesson>{SLUG}))?)?/?"
    rf"|(?P<bare>{SLUG}))$",
    re.IGNORECASE,
)
#: How a lesson words the goal of a practice position.
_GOALS = {"checkmate": "Play for checkmate.", "draw": "Hold the draw."}


def lesson_from(target: str) -> str:
    """The lesson a target names, by its URL or its slug."""
    m = match_target(_TARGET, target, "lesson")
    lesson = m["lesson"] or m["bare"]
    if lesson is None:
        whole = "a band" if m["band"] else "all"
        raise WholeSection(
            f"{target!r} is {whole} of the Endgame Course; "
            "give one lesson's URL or slug"
        )
    return lesson.lower()


async def _bands(fetcher: Fetcher, url: str) -> list[dict[str, Any]]:
    html = await fetcher.get_text(url, headers={})
    return embedded(html, "prerender-page-data", url)["course"]["bands"]


def _read_block(block: dict[str, Any], subject: str) -> Game | list[str]:
    """A block's game, or its paragraphs if it has no position."""
    kind, data = block["type"], block["data"]
    title = data["title"]
    if kind == "text_section":
        return [title, data["body"]]
    if kind == "list_section":
        return [title, "\n".join(f"- {item}" for item in data["items"])]
    if kind in ("quiz", "faq"):
        return [title, *(f"{x['question']}\n{x['answer']}" for x in data["items"])]
    if kind == "interactive_board":
        return Game(data["startingFen"], [title], " ".join(data["moves"]))
    if kind == "static_diagram":
        return Game(data["fen"], [title, data["body"]])
    if kind == "practice_position":
        return Game(data["fen"], [title, data["prompt"], _GOALS[data["target"]]])
    raise FetchError(f"{subject} has a block of an unknown kind: {kind!r}")


def _games(band: dict[str, Any], lesson: dict[str, Any], subject: str) -> list[Game]:
    """The lesson's games, each with the text that goes with it."""
    games: list[Game] = []
    leading = [band["title"], band["intro"], lesson["subtitle"], lesson["description"]]
    for block in lesson["blocks"]:
        read = _read_block(block, subject)
        if isinstance(read, Game):
            read.before = leading + read.before
            games.append(read)
            leading = []
        elif leading or block["type"] == "text_section":
            leading += read
        else:
            games[-1].after += read
    games[-1].after += leading
    return games


def lesson_pgn(band: dict[str, Any], lesson: dict[str, Any]) -> str:
    subject = f"IgniteChess lesson {lesson['slug']!r}"
    return "\n\n".join(
        game_pgn(
            game,
            lesson["title"],
            {
                "Event": lesson["title"],
                "Round": str(number),
                "IgniteChessSlug": lesson["slug"],
                "IgniteChessBand": band["slug"],
            },
            f"{subject} game {number}",
        )
        for number, game in enumerate(_games(band, lesson, subject), start=1)
    )


class EndgameCourseExtractor(Extractor[None]):
    """One lesson of the Endgame Course."""

    key = "ignitechess:endgame-course"
    url_patterns = under("endgame-course")

    def __init__(self, target: str) -> None:
        super().__init__()
        self.lesson = lesson_from(target)

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], None]:
        # Numbered before filtering, so a number is the lesson's place in its band.
        refs = [
            ItemRef(
                id=f"{band['slug']}/{lesson['slug']}",
                path=(
                    f"{b:02d}-{slugify(band['slug'])}",
                    f"{n:02d}-{slugify(lesson['slug'])}",
                ),
            )
            for b, band in enumerate(await _bands(fetcher, COURSE), start=1)
            for n, lesson in enumerate(band["lessons"], start=1)
            if lesson["slug"] == self.lesson
        ]
        if not refs:
            raise UnknownTarget(
                f"IgniteChess's Endgame Course has no lesson {self.lesson!r}"
            )
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        return collection, refs, None

    async def _fetch(self, context: None, fetcher: Fetcher, ref: ItemRef) -> GameItem:
        band, lesson = next(
            (band, lesson)
            for band in await _bands(fetcher, f"{COURSE}/{ref.id}")
            for lesson in band["lessons"]
            if lesson["slug"] == self.lesson
        )
        return GameItem(pgn=lesson_pgn(band, lesson))
