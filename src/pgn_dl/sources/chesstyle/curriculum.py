"""Chesstyle's curriculum (chesstyle.net/learn/lessons).

The curriculum is 48 lessons in six stages, from Complete beginner to Master. A
lesson is a few steps of four kinds: ``teach`` (text, a board, and lines played
out on it), ``move`` (a move to find, with a hint, the moves the board answers
with, and an explanation once it is found), ``choice`` (a question with a few
answers to pick from) and, at the Master stage, ``workshop`` (a position to
analyse, questions to answer, and coaching notes, shown once the learner has
saved an analysis). Some teach and choice steps have no board. The lessons are
compiled into the site's scripts (see ``module.py``), with a table sending the
id of each of the site's older lessons to a lesson of the curriculum, which the
lesson page opens in its place.

Each lesson is one file, in a directory per stage, with a game per step that
has a board. The game comment is the step's title, text and prompt, then a move
step's hint, a choice step's answers and which one is right, or a workshop's
questions and coaching notes. A teach step's lines are played from its
position, the first as the mainline and the others as variations from where
they depart; a move step's line is the move, then the board's answers. Each
line's note, or the step's explanation, follows its last move. A step without a
board follows the game before it, after its moves. The lesson's summary opens
the first game, and the habit it ends on ("Take into your next game") closes
the last.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ...core.extractor import Extractor, WholeSection
from ...core.fetch import Fetcher, FetchError, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef, MoveNode
from ...core.paths import slugify
from ...core.pgn import game_to_pgn
from ...javascript import ScriptError
from .bundle import find_chunk
from .module import Module, optional_string, string, strings
from .pgn import SITE, after_moves, paragraphs, play, players, position
from .urls import HOST, SLUG

#: What the lesson page's back link calls it.
COLLECTION_NAME = "Curriculum"
#: The chunk the lessons are compiled into, and a marker in its text.
STEM, MARKER = "index", 'type:"teach"'
#: The lesson list: every stage's lessons spread into one, ``[...S,...X,...]``.
LESSONS = re.compile(r"\[\.\.\.[\w$]+(?:,\.\.\.[\w$]+)*\]\Z")
#: The older lessons' table, id to lesson, with a key the build left unquoted:
#: ``{"lesson-pins":"pins-and-skewers",...,opposition:"king-opposition",...}``.
LEGACY = re.compile(r'\{(?:(?:"[\w-]+"|[\w$]+):"[\w-]+",?)+\}\Z')
#: What the lesson page heads the habit with.
HABIT = "Take into your next game"


@dataclass(frozen=True)
class Line:
    moves: tuple[str, ...]  # UCI or SAN, from the step's position
    note: str  # after the last move


@dataclass(frozen=True)
class Step:
    number: int  # from 1, as the site counts a lesson's steps
    fen: str | None  # None for a step without a board
    text: tuple[str, ...]  # paragraphs, before any move
    lines: tuple[Line, ...] = ()


@dataclass(frozen=True)
class Lesson:
    id: str
    stage: str  # the stage's id, such as "amateur"
    title: str
    summary: str  # the line under the title
    habit: str  # the one thing to take into the next game
    steps: tuple[Step, ...]


def _list(value: Any, what: str) -> list[Any]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ScriptError(f"expected a list for {what}")
    return value


def _demonstration(raw: Any, what: str) -> Line:
    moves = raw.get("moves") if isinstance(raw, dict) else None
    if not isinstance(moves, str) or not moves.split():
        raise ScriptError(f"{what} plays out a line without moves")
    return Line(
        tuple(moves.split()), optional_string(raw.get("note"), f"{what}'s note")
    )


def _step(raw: Any, number: int, subject: str) -> Step:
    """A step, its text put together as the site shows its kind of step."""
    what = f"{subject} step {number}"
    if not isinstance(raw, dict):
        raise ScriptError(f"{what} is not an object")
    kind, fen = raw.get("type"), raw.get("fen")
    if fen is not None and not isinstance(fen, str):
        raise ScriptError(f"{what}'s position is not a string")
    # The page shows any step's text and prompt under its title, when it has them.
    text = [
        string(raw.get("title"), f"{what}'s title"),
        *strings(raw.get("body"), f"{what}'s text"),
    ]
    if prompt := optional_string(raw.get("prompt"), f"{what}'s prompt"):
        text.append(prompt)
    lines: tuple[Line, ...] = ()
    if kind == "teach":
        lines = tuple(
            _demonstration(line, what)
            for line in _list(raw.get("demonstration"), f"{what}'s lines")
        )
    elif kind == "move":
        if hint := optional_string(raw.get("hint"), f"{what}'s hint"):
            text.append(f"Hint: {hint}")
        explanation = optional_string(raw.get("explanation"), f"{what}'s explanation")
        lines = tuple(
            Line(strings(line, f"{what}'s line"), explanation)
            for line in _list(raw.get("lines"), f"{what}'s lines")
        )
        if not lines or not all(line.moves for line in lines):
            raise ScriptError(f"{what} asks for a move but gives none")
    elif kind == "choice":
        options = strings(raw.get("options"), f"{what}'s answers")
        answer = raw.get("answer")
        # The answers are lettered from A, and there is no letter past Z.
        if not (
            isinstance(answer, int)
            and not isinstance(answer, bool)
            and 0 <= answer < len(options) <= 26
        ):
            raise ScriptError(f"{what}'s right answer is not one of its answers")
        letters = [chr(ord("A") + n) for n in range(len(options))]
        explanation = optional_string(raw.get("explanation"), f"{what}'s explanation")
        text += [
            "\n".join(
                f"{letter}. {option}" for letter, option in zip(letters, options)
            ),
            f"Answer: {letters[answer]}. {explanation}".strip(),
        ]
    elif kind == "workshop":
        questions = strings(raw.get("questions"), f"{what}'s questions")
        notes = strings(raw.get("modelNotes"), f"{what}'s coaching notes")
        if questions:
            text.append("\n".join(f"- {question}" for question in questions))
        if notes:
            text += ["Coaching notes", *notes]
    else:
        raise ScriptError(f"{what} is of an unknown kind: {kind!r}")
    if lines and fen is None:
        raise ScriptError(f"{what} plays moves without a board")
    return Step(number, fen, tuple(text), lines)


def _lesson(raw: Any) -> Lesson:
    if not isinstance(raw, dict):
        raise ScriptError("a lesson of the curriculum is not an object")
    lesson_id = string(raw.get("id"), "a lesson's id")
    subject = f"Chesstyle lesson {lesson_id!r}"
    return Lesson(
        id=lesson_id,
        stage=string(raw.get("stage"), f"{subject}'s stage"),
        title=string(raw.get("title"), f"{subject}'s title"),
        summary=optional_string(raw.get("summary"), f"{subject}'s summary"),
        habit=optional_string(raw.get("habit"), f"{subject}'s habit"),
        steps=tuple(
            _step(step, number, subject)
            for number, step in enumerate(
                _list(raw.get("steps"), f"{subject}'s steps"), start=1
            )
        ),
    )


def read_curriculum(script: str) -> tuple[list[Lesson], dict[str, str]]:
    """Every lesson in the site's order, and the older lessons' table."""
    module = Module(script)
    lessons = module.export(LESSONS, "the lesson list")
    if not isinstance(lessons, list) or not lessons:
        raise ScriptError("the curriculum lists no lessons")
    # LEGACY's shape admits only an object of strings.
    legacy = module.export(LEGACY, "the older lessons' table")
    return [_lesson(raw) for raw in lessons], legacy


async def fetch_curriculum(fetcher: Fetcher) -> tuple[list[Lesson], dict[str, str]]:
    return read_curriculum(await find_chunk(fetcher, STEM, MARKER))


@dataclass
class _Game:
    """One game of a lesson while its text is gathered."""

    step: Step
    fen: str  # the step's board; a step without one has no game
    leading: list[str]
    trailing: list[str] = field(default_factory=list)


def _step_game(lesson: Lesson, game: _Game) -> GameItem:
    """A step's game: its board, its lines, and the text around them."""
    step = game.step
    subject = f"Chesstyle lesson {lesson.id!r} step {step.number}"
    board = position(game.fen, subject)
    root = MoveNode(san=None)
    comment = paragraphs(*game.leading)
    # Every line starts at the step's position, so a line that shares its first
    # moves with one before it branches off it where they differ.
    for line in step.lines:
        node, at = root, board
        for move in line.moves:
            node, at = play(node, at, move, subject)
        node.post_comment = paragraphs(node.post_comment, line.note)
    headers = {
        "Event": lesson.title,
        "Site": SITE,
        "Round": str(step.number),
        **players(lesson.title, board.turn),
        "ChesstyleLessonId": lesson.id,
        "ChesstyleStage": lesson.stage,
    }
    return GameItem(
        headers=headers,
        starting_fen=game.fen,
        comment=after_moves(root, comment, *game.trailing),
        root=root,
    )


def lesson_games(lesson: Lesson) -> list[GameItem]:
    """A lesson's games, one per step with a board, the other steps' text in them."""
    games: list[_Game] = []
    leading = [lesson.summary]
    for step in lesson.steps:
        if step.fen is None:
            (games[-1].trailing if games else leading).extend(step.text)
        else:
            games.append(_Game(step, step.fen, [*leading, *step.text]))
            leading = []
    if not games:
        raise FetchError(f"Chesstyle lesson {lesson.id!r} has no board to write")
    if lesson.habit:
        games[-1].trailing.append(f"{HABIT}: {lesson.habit}")
    return [_step_game(lesson, game) for game in games]


def lesson_pgn(collection: Collection, lesson: Lesson) -> str:
    return "\n\n".join(game_to_pgn(collection, game) for game in lesson_games(lesson))


_URL = re.compile(rf"^{HOST}/learn/lessons/?(?:[?#]|$)", re.IGNORECASE)
_ID = re.compile(SLUG, re.IGNORECASE)


def lesson_from(target: str) -> str:
    """The lesson a curriculum URL names (``?lesson=knight-forks``), or a bare id."""
    target = target.strip()
    if _ID.fullmatch(target):
        return target.lower()
    if _URL.match(target) is None:
        raise ValueError(f"could not read a Chesstyle lesson from {target!r}")
    # The lesson page names its lesson in the query; without one, the page is
    # the list of every lesson, or of one stage's (?stage=amateur).
    query = parse_qs(urlsplit(target).query)
    lesson = query.get("lesson", [""])[0].strip()
    if not lesson:
        stage = "stage" in query
        whole = "a stage of the curriculum" if stage else "all of the curriculum"
        raise WholeSection(
            f"{target!r} is {whole}; give one lesson's URL "
            "(chesstyle.net/learn/lessons?lesson=knight-forks) or id"
        )
    return lesson.lower()


def layout(lessons: list[Lesson]) -> list[tuple[Lesson, tuple[str, str]]]:
    """Every lesson with its path: stage directory, then lesson, both numbered.

    Stages are numbered in the order the lessons list has them, beginner first.
    """
    stages = list(dict.fromkeys(lesson.stage for lesson in lessons))
    counts: Counter[str] = Counter()
    placed = []
    for lesson in lessons:
        counts[lesson.stage] += 1
        stage = f"{stages.index(lesson.stage) + 1:02d}-{slugify(lesson.stage)}"
        name = f"{counts[lesson.stage]:02d}-{slugify(lesson.id)}"
        placed.append((lesson, (stage, name)))
    return placed


@dataclass
class _Context:
    collection: Collection
    lessons: dict[str, Lesson]


class CurriculumExtractor(Extractor[_Context]):
    """The lesson of the curriculum a URL or id names."""

    key = "chesstyle:curriculum"
    url_patterns = (_URL,)

    def __init__(self, target: str) -> None:
        super().__init__()
        self.lesson = lesson_from(target)

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], _Context]:
        lessons, legacy = await fetch_curriculum(fetcher)
        # As on the lesson page, an older lesson's id opens the lesson it maps to.
        wanted = legacy.get(self.lesson, self.lesson)
        placed = [(x, path) for x, path in layout(lessons) if x.id == wanted]
        if not placed:
            raise UnknownTarget(f"Chesstyle's curriculum has no lesson {self.lesson!r}")
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        refs = [ItemRef(id=x.id, path=path) for x, path in placed]
        return collection, refs, _Context(collection, {x.id: x for x, _ in placed})

    async def _fetch(
        self, context: _Context, fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        return GameItem(pgn=lesson_pgn(context.collection, context.lessons[ref.id]))
