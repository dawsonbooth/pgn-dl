"""Chesstyle's opening courses (chesstyle.net/learn/openings/course/<id>).

Each of the 22 courses teaches an opening from one side in a few lines, each a
sequence of moves from the starting position with the coach's notes on some of
them: what the move is for, and often a tip. They are compiled into the site's
scripts (see ``module.py``).

A course is a collection with a file per line, numbered in the course's order:
the line's moves with each note after its move, the line's name as the event
and the course's name on the side it is played from. The first line also opens
with the course's tagline. A note whose move is not the line's move at that
point fails the line rather than go on the wrong move.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import chess

from ...core.extractor import Extractor
from ...core.fetch import Fetcher, FetchError, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef, MoveNode
from ...core.paths import slugify
from ...javascript import ScriptError
from .bundle import find_chunk
from .module import Module, optional_string, string
from .pgn import SITE, paragraphs, play, players
from .urls import slug_from, under

#: The chunk the courses are compiled into, and a marker in its text.
STEM, MARKER = "openingTrainerService", "annotations:{"
#: The course list: ``[{id:"italian-game-basics",name:"Italian Game",...``.
COURSES = re.compile(r'\[\{id:"[\w-]+",name:"')

_SIDES = {"white": chess.WHITE, "black": chess.BLACK}


@dataclass(frozen=True)
class Note:
    move: str  # SAN: the move the note is written for
    text: str
    tip: str


@dataclass(frozen=True)
class Line:
    name: str
    moves: tuple[str, ...]  # UCI, from the starting position
    notes: dict[int, Note]  # by ply, 0 for the first move


@dataclass(frozen=True)
class Course:
    id: str
    name: str
    subtitle: str  # the tagline under the course's name
    side: chess.Color  # the side the course is played from
    lines: tuple[Line, ...]


def _note(ply: str, raw: Any, what: str) -> tuple[int, Note]:
    """A note and the ply it is for, which the site writes as its key."""
    if not ply.isdigit():
        raise ScriptError(f"{what} has a note for no move: {ply!r}")
    if not isinstance(raw, dict):
        raise ScriptError(f"{what}'s note {ply} is not an object")
    return int(ply), Note(
        move=string(raw.get("move"), f"{what}'s note {ply}"),
        text=string(raw.get("text"), f"{what}'s note {ply}"),
        tip=optional_string(raw.get("tip"), f"{what}'s tip {ply}"),
    )


def _line(raw: Any, what: str) -> Line:
    if not isinstance(raw, dict):
        raise ScriptError(f"{what} is not an object")
    notes = raw.get("annotations") or {}
    if not isinstance(notes, dict):
        raise ScriptError(f"{what}'s notes are not an object")
    return Line(
        name=string(raw.get("name"), f"{what}'s name"),
        moves=tuple(string(raw.get("moves"), f"{what}'s moves").split()),
        notes=dict(_note(ply, note, what) for ply, note in notes.items()),
    )


def _course(raw: Any) -> Course:
    if not isinstance(raw, dict):
        raise ScriptError("an opening course is not an object")
    course_id = string(raw.get("id"), "an opening course's id")
    what = f"Chesstyle course {course_id!r}"
    side, lines = raw.get("side"), raw.get("lines")
    if side not in _SIDES:
        raise ScriptError(f"{what} is played from no side: {side!r}")
    if not isinstance(lines, list) or not lines:
        raise ScriptError(f"{what} has no lines")
    return Course(
        id=course_id,
        name=string(raw.get("name"), f"{what}'s name"),
        subtitle=optional_string(raw.get("subtitle"), f"{what}'s tagline"),
        side=_SIDES[side],
        lines=tuple(
            _line(line, f"{what} line {n}") for n, line in enumerate(lines, start=1)
        ),
    )


def read_courses(script: str) -> list[Course]:
    """Every opening course, in the site's order."""
    courses = Module(script).export(COURSES, "the course list")
    if not isinstance(courses, list):
        raise ScriptError("the opening courses are not a list")
    return [_course(raw) for raw in courses]


async def fetch_courses(fetcher: Fetcher) -> list[Course]:
    return read_courses(await find_chunk(fetcher, STEM, MARKER))


def line_game(course: Course, number: int) -> GameItem:
    """Line ``number`` of ``course``, counted from 1, as a game."""
    line = course.lines[number - 1]
    subject = f"Chesstyle course {course.id!r} line {number}"
    root = MoveNode(san=None)
    node, board = root, chess.Board()
    for ply, move in enumerate(line.moves):
        node, board = play(node, board, move, subject)
        note = line.notes.get(ply)
        if note is None:
            continue
        if note.move != node.san:
            raise FetchError(f"{subject} puts its note for {note.move} on {node.san}")
        node.post_comment = paragraphs(note.text, note.tip)
    if past := [ply for ply in line.notes if ply >= len(line.moves)]:
        raise FetchError(
            f"{subject} has a note for its half-move {min(past) + 1}, past its end"
        )
    # Readers key on Event, so that names the line; the course has a header of
    # its own, which says where the file came from.
    headers = {
        "Event": line.name,
        "Site": SITE,
        **players(course.name, course.side),
        "ChesstyleCourse": course.name,
        "ChesstyleCourseId": course.id,
    }
    return GameItem(
        headers=headers, comment=course.subtitle if number == 1 else "", root=root
    )


class OpeningCoursesExtractor(Extractor[Course]):
    """The opening course a URL or id names, a file per line."""

    key = "chesstyle:opening-courses"
    url_patterns = under("learn/openings/course")

    def __init__(self, target: str) -> None:
        super().__init__()
        self.course = slug_from(target, "learn/openings/course", "opening course")

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], Course]:
        courses = await fetch_courses(fetcher)
        course = next((c for c in courses if c.id == self.course), None)
        if course is None:
            raise UnknownTarget(f"Chesstyle has no opening course {self.course!r}")
        refs = [
            ItemRef(id=str(n), path=(f"{n:02d}-{slugify(line.name, 'line')}",))
            for n, line in enumerate(course.lines, start=1)
        ]
        return self.collection(slug=course.id, name=course.name), refs, course

    async def _fetch(self, context: Course, fetcher: Fetcher, ref: ItemRef) -> GameItem:
        return line_game(context, int(ref.id))
