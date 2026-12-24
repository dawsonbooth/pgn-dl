"""ChessMind's Endgame Training (chessmind.ai/endgame-training/<slug>).

Each lesson is a position to win or to hold against an engine, with a solution.
Most give the key idea, and some an introduction too. A visitor is served no
lesson. A free account can open a few, and requesting one may count as opening
it.

A run writes one lesson, numbered by its place among all the site's lessons.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import chess

from ...core.extractor import Extractor
from ...core.fetch import Fetcher, FetchError
from ...core.models import Arrow, Collection, GameItem, Highlight, ItemRef, MoveNode
from ...core.paths import slugify
from . import auth
from .client import Client
from .pgn import SITE, move_node, paragraphs, players, text
from .urls import slug_from, under

COLLECTION_NAME = "Endgame Training"

#: A drawing as ChessBase writes one, and the colours the site draws in.
_SQUARE = re.compile(r"([GRY])([a-h][1-8])")
_ARROW = re.compile(r"([GRY])([a-h][1-8])([a-h][1-8])")
_COLORS = {"G": "green", "R": "red", "Y": "yellow"}


def _drawings(listed: str | None, shape: re.Pattern[str]) -> Iterator[tuple[str, ...]]:
    """The colour and squares of each drawing in a list like ``Rf4,Gd5``."""
    for drawing in filter(None, map(str.strip, (listed or "").split(","))):
        if (m := shape.fullmatch(drawing)) is None:
            raise FetchError(f"cannot read the drawing {drawing!r}")
        yield m.groups()


def _draw(node: MoveNode, squares: str | None, arrows: str | None) -> None:
    """Add ``squares`` (``Rf4,Gd5``) and ``arrows`` (``Gd2d4``) to ``node``."""
    for color, square in _drawings(squares, _SQUARE):
        node.highlights.append(Highlight(square, _COLORS[color]))
    for color, start, end in _drawings(arrows, _ARROW):
        node.arrows.append(Arrow(start, end, _COLORS[color]))


def _read_solution(solution: list[dict[str, Any]], node: MoveNode) -> None:
    """Add ``solution`` after ``node``.

    A move's ``variations`` are lines played instead of it.
    """
    for entry in solution:
        child = move_node(entry["san"] + (entry.get("nag") or ""), entry)
        _draw(child, entry.get("csl"), entry.get("cal"))
        node.children.append(child)
        for line in entry.get("variations") or ():
            _read_solution(line, node)
        node = child


def _task(lesson: dict[str, Any], subject: str) -> str:
    """What the lesson asks for, in the app's words."""
    if lesson["objective"] == "WIN":
        return "Win this position."
    if lesson["objective"] == "HOLD":
        return f"Hold the draw for {lesson['hold_moves']:d} moves."
    raise FetchError(f"{subject} has an unknown objective {lesson['objective']!r}")


class EndgameTrainingExtractor(Extractor[dict[str, Any]]):
    """The endgame lesson a URL or slug names."""

    key = "chessmind:endgame-training"
    url_patterns = (under("endgame-training"),)

    def __init__(self, target: str) -> None:
        super().__init__()
        self.lesson = slug_from(target, "endgame-training", "endgame lesson")

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], dict[str, Any]]:
        client = Client(fetcher, token=auth.load_token())
        lesson = await client.lesson(self.lesson)
        if lesson["is_locked"]:
            subject = f"ChessMind endgame lesson {self.lesson}"
            raise FetchError(client.locked(subject), status=403)
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        path = (f"{lesson['sort_order'] + 1:02d}-{self.lesson}",)
        return collection, [ItemRef(id=self.lesson, path=path)], lesson

    async def _fetch(
        self, context: dict[str, Any], fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        # Discovery requested the whole lesson, so nothing is requested here.
        lesson = context
        subject = f"ChessMind endgame lesson {ref.id}"
        if not lesson["solution"]:
            raise FetchError(f"{subject} has no solution")
        root = MoveNode(san=None)
        _read_solution(lesson["solution"], root)
        _draw(root, lesson["start_csl"], lesson["start_cal"])
        idea, title = text(lesson["idea"]), text(lesson["title"])
        return GameItem(
            headers={
                "Event": title,
                "Site": SITE,
                **players(title, chess.Board(lesson["fen"]).turn),
                "ChessmindLessonId": ref.id,
                "ChessmindSection": lesson["section"],
            },
            starting_fen=lesson["fen"],
            comment=paragraphs(
                _task(lesson, subject),
                f"Key idea: {idea}" if idea else "",
                text(lesson["intro"]),
            ),
            root=root,
        )
