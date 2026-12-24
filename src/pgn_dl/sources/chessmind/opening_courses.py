"""ChessMind's opening courses (chessmind.ai/openings/<slug>/learn).

A course teaches an opening from one side, in lines from the starting position
with the coach's comments. Most lines are tagged by how the opponent plays:
``main``, ``suboptimal`` or ``blunder``. One request returns the whole course.

A course is a collection with a file per line, numbered in the course's order.
The first move to reach a pawn structure the app knows is followed by the
structure's name and each side's plans.

A visitor is served the first line only. The others are listed without their
moves, and a run stops at the first of those.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import chess

from ...core.extractor import Extractor
from ...core.fetch import Fatal, Fetcher, FetchError
from ...core.models import Collection, GameItem, ItemRef, MoveNode
from ...core.paths import slugify
from . import auth
from .client import Client
from .pgn import SITE, paragraphs, players, read_moves, text
from .urls import slug_from, under

_SIDES = {"w": chess.WHITE, "b": chess.BLACK}


def _label(line: dict[str, Any]) -> str:
    """What the app calls a line, from its tag: "main line", or "" with none."""
    return f"{line['tag']} line" if line["tag"] else ""


def _plans(structure: dict[str, Any]) -> str:
    """A pawn structure's name and each side's plans."""
    sides = (("White", structure["white_plans"]), ("Black", structure["black_plans"]))
    return paragraphs(
        f"Pawn structure: {structure['name']}",
        *("\n- ".join([f"{side} plans:", *plans]) for side, plans in sides),
    )


def _add_plans(root: MoveNode, moves: list[dict[str, Any]]) -> None:
    """Put each pawn structure after the first move that reaches it."""
    node, seen = root, set()
    for move in moves:
        node, structure = node.children[0], move["pawn_structure"]
        if structure and structure["code"] not in seen:
            seen.add(structure["code"])
            node.post_comment = paragraphs(node.post_comment, _plans(structure))


@dataclass
class _Context:
    client: Client
    lines: list[dict[str, Any]]


class OpeningCoursesExtractor(Extractor[_Context]):
    """The opening course a URL or slug names, a file per line."""

    key = "chessmind:opening-courses"
    url_patterns = (under("openings"),)

    def __init__(self, target: str) -> None:
        super().__init__()
        self.course = slug_from(target, "openings", "opening course")

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], _Context]:
        client = Client(fetcher, token=auth.saved_token())
        course = (await client.course(self.course))["book"]
        name, lines = text(course["title"]), course["pgn_games"]
        if not lines:
            raise FetchError(f"ChessMind course {self.course} has no lines")
        slug = course["url"]  # the target may be the course's other name
        collection = self.collection(
            slug=slug,
            name=name,
            headers={
                "Site": SITE,
                **players(name, _SIDES[course["interest_color"]]),
                "ChessmindCourse": name,
                "ChessmindCourseId": slug,
            },
        )
        refs = [
            ItemRef(id=str(n), path=(f"{n:02d}-{slugify(_label(line), 'line')}",))
            for n, line in enumerate(lines, start=1)
        ]
        return collection, refs, _Context(client, lines)

    async def _fetch(
        self, context: _Context, fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        line = context.lines[int(ref.id) - 1]
        subject = f"ChessMind course {self.course} line {ref.id}"
        if line["is_locked"]:
            raise Fatal(context.client.locked(subject))
        moves, headers = line["pgn_json"]["pgn"], line["pgn_json"]["headers"]
        if not moves:
            raise FetchError(f"{subject} has no moves")
        root = MoveNode(san=None)
        read_moves(moves, root)
        _add_plans(root, moves)
        label = _label(line)
        return GameItem(
            headers={"Event": f"Line {ref.id}: {label}" if label else f"Line {ref.id}"},
            starting_fen=headers["Fen"],
            comment=text(headers["Comment"]),
            root=root,
        )
