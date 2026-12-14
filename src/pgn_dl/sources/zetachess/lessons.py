"""ZetaChess lessons, from the script or the API, and the files they make.

The app shows every lesson the same way: its name, a summary and paragraphs,
a board with a caption when it has one, then exercises. The library's lessons
are compiled into the script, in Turkish. The endgame lessons the API serves
(``/api/lessons/<id>``) are a board and prose, their key points shown as
"• " lines after the paragraphs, with no exercises. The principle lessons
join the prose and board the Skills tab shows, from the API, with the
exercises the daily session shows, from the script; the reasons why are
paragraphs and what to do instead "• " lines.

Exercises are of four kinds:

- ``move``: a position, a prompt, the moves it accepts (UCI) and, if it has
  one, an explanation shown once an accepted move is played (a mate exercise
  takes any mate; pgn-dl writes the ones it lists);
- ``sequence``: the same, a move at a time with the board replying in
  between, and always with an explanation;
- ``quiz``: a question, its answers and the right one, some with a board;
- ``reach``: a piece moved around an empty board to collect stars, a puzzle
  of its own rather than a chess position, which is left out.

The app takes a move by its squares alone and makes a pawn reaching the last
rank a queen, so an accepted move naming another piece is played as a queen; a
reply promotes to the piece it names, or to a queen. The two screens with a
lesson board draw its arrows in tones of their own: the endgame lesson's as
good, bad or, for any other tone, other; the Skills tab's as good or, for any
other, bad.

A lesson is one file. Its text opens the first game, which is the lesson's
board when it has one. A Start chess lesson's text comes after its unit's
heading and summary. Each move or sequence exercise is a game: the prompt, the
first accepted line as the mainline and the others as variations, the
explanation after the mainline's last move. A quiz with a board is a game of
its own; one without follows the moves of the game before it, or leads the
next game when it comes first. A lesson with no board at all is set at the
standard position.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import chess

from ...core.models import Collection, GameItem, MoveNode
from ...core.pgn import game_to_pgn
from .bundle import App
from .pgn import SITE, UCI, after_moves, draw, paragraphs, play_uci, players, position
from .values import (
    Unreadable,
    integer,
    obj,
    objects,
    optional_text,
    string,
    text,
    texts,
)


@dataclass(frozen=True)
class Board:
    fen: str
    white: bool  # seen from White's side
    arrows: tuple[Sequence[object], ...] = ()  # from, to, tone
    squares: tuple[str, ...] = ()
    caption: str = ""


@dataclass(frozen=True)
class Exercise:
    number: int  # from 1, as the app counts a lesson's exercises
    fen: str | None  # None for a quiz without a board
    text: tuple[str, ...]  # paragraphs, before the exercise's own moves
    lines: tuple[tuple[str, ...], ...] = ()  # UCI from fen; the first is the mainline
    note: str = ""  # after the mainline's last move


@dataclass(frozen=True)
class Lesson:
    id: str
    name: str
    summary: str
    paragraphs: tuple[str, ...]
    exercises: tuple[Exercise, ...] = ()
    board: Board | None = None


def _accepted(value: Any, what: str) -> tuple[str, ...]:
    """The moves an exercise, or one of its steps, accepts, as the app plays them."""
    moves = texts(value, f"{what}'s moves")
    if not moves:
        raise Unreadable(f"{what} accepts no move")
    # By their squares: the piece a promotion names is dropped.
    return tuple(move[:4] if UCI.fullmatch(move) else move for move in moves)


def _exercise(raw: Any, number: int, app: App, subject: str) -> Exercise | None:
    what = f"{subject} exercise {number}"
    data = obj(raw, what)
    kind = data.get("kind")
    if kind == "reach":
        return None
    if kind == "quiz":
        options = texts(data.get("options"), f"{what}'s answers", app.english)
        answer = integer(data.get("answer"), f"{what}'s answer")
        # The answers are lettered from A, and there is no letter past Z.
        if not 0 <= answer < len(options) <= 26:
            raise Unreadable(f"{what}'s answer is not one of its answers")
        letters = [chr(ord("A") + n) for n in range(len(options))]
        explain = string(data.get("explain"), f"{what}'s explanation", app.english)
        fen = data.get("fen")
        return Exercise(
            number,
            None if fen is None else text(fen, f"{what}'s position"),
            (
                text(data.get("question"), f"{what}'s question", app.english),
                "\n".join(
                    f"{letter}. {option}" for letter, option in zip(letters, options)
                ),
                f"Answer: {letters[answer]}. {explain}".strip(),
            ),
        )
    if kind not in ("move", "sequence"):
        raise Unreadable(f"{what} is of a kind pgn-dl does not know: {kind!r}")
    fen = text(data.get("fen"), f"{what}'s position")
    prompt = string(data.get("text"), f"{what}'s prompt", app.english)
    if kind == "move":
        # Unlike a sequence's, a move exercise's explanation is optional in the app.
        note = optional_text(data.get("explain"), f"{what}'s explanation", app.english)
        accepted = _accepted(data.get("accept"), what)
        return Exercise(number, fen, (prompt,), tuple((m,) for m in accepted), note)
    note = string(data.get("explain"), f"{what}'s explanation", app.english)
    steps = objects(data.get("steps"), f"{what}'s steps")
    if not steps:
        raise Unreadable(f"{what} has no steps")
    mainline: list[str] = []
    others: list[tuple[str, ...]] = []
    for step in steps:
        first, *rest = _accepted(step.get("accept"), what)
        # Another accepted move branches off where the step's move is played.
        others += [(*mainline, move) for move in rest]
        mainline.append(first)
        if reply := optional_text(step.get("reply"), f"{what}'s reply"):
            mainline.append(reply)
    return Exercise(number, fen, (prompt,), (tuple(mainline), *others), note)


def _exercises(value: Any, app: App, subject: str) -> tuple[Exercise, ...]:
    read = (
        _exercise(raw, number, app, subject)
        for number, raw in enumerate(objects(value, f"{subject}'s exercises"), start=1)
    )
    return tuple(exercise for exercise in read if exercise is not None)


def _endgame_tone(tone: object) -> str:
    """An arrow's tone as an endgame lesson's screen draws it."""
    return tone if isinstance(tone, str) and tone in ("good", "bad") else "other"


def _principle_tone(tone: object) -> str:
    """An arrow's tone as the Skills tab draws it."""
    return "good" if tone == "good" else "bad"


def _board(raw: Any, subject: str, tone: Callable[[object], str]) -> Board:
    """A lesson's board as the API gives it, its arrows in the tones ``tone`` gives."""
    what = f"{subject}'s board"
    data = obj(raw, what)
    drawn = []
    for arrow in objects(data.get("arrows"), f"{what}'s arrows"):
        drawn.append((arrow.get("from"), arrow.get("to"), tone(arrow.get("tone"))))
    return Board(
        fen=text(data.get("fen"), f"{what}'s position"),
        white=data.get("orientation") != "black",
        arrows=tuple(drawn),
        squares=texts(data.get("marks"), f"{what}'s marks"),
        caption=optional_text(data.get("caption"), f"{what}'s caption"),
    )


def read_lesson(raw: Any, app: App) -> Lesson:
    """A lesson compiled into the script."""
    data = obj(raw, "a ZetaChess lesson")
    lesson_id = text(data.get("id"), "a ZetaChess lesson's id")
    subject = f"ZetaChess lesson {lesson_id!r}"
    return Lesson(
        id=lesson_id,
        name=text(data.get("name"), f"{subject}'s name", app.english),
        summary=string(data.get("summary"), f"{subject}'s summary", app.english),
        paragraphs=texts(
            data.get("paragraphs"), f"{subject}'s paragraphs", app.english
        ),
        exercises=_exercises(data.get("exercises"), app, subject),
    )


def read_api_lesson(lesson_id: str, raw: Any) -> Lesson:
    """A lesson the API serves, already in English, as the app shows it."""
    subject = f"ZetaChess lesson {lesson_id!r}"
    data = obj(raw, subject)
    points = texts(data.get("keyPoints"), f"{subject}'s key points")
    return Lesson(
        id=lesson_id,
        name=text(data.get("name"), f"{subject}'s name"),
        summary=string(data.get("summary"), f"{subject}'s summary"),
        paragraphs=(
            *texts(data.get("paragraphs"), f"{subject}'s paragraphs"),
            *(f"• {point}" for point in points),
        ),
        board=_board(data.get("example"), subject, _endgame_tone),
    )


def read_principle_lesson(raw: Any, exercises: Any, app: App) -> Lesson:
    """A principle lesson: the API's prose and board, the script's exercises."""
    data = obj(raw, "a ZetaChess principle lesson")
    lesson_id = text(data.get("id"), "a ZetaChess principle lesson's id")
    subject = f"ZetaChess principle lesson {lesson_id!r}"
    instead = texts(data.get("doInstead"), f"{subject}'s lines of advice")
    return Lesson(
        id=lesson_id,
        name=text(data.get("name"), f"{subject}'s name"),
        summary=string(data.get("summary"), f"{subject}'s summary"),
        paragraphs=(
            *texts(data.get("lesson"), f"{subject}'s reasons"),
            *(f"• {line}" for line in instead),
        ),
        exercises=_exercises(exercises, app, subject),
        board=_board(data.get("example"), subject, _principle_tone),
    )


@dataclass
class _Game:
    """One game of a lesson while its text is gathered."""

    fen: str
    leading: list[str]
    exercise: Exercise | None = None
    board: Board | None = None
    trailing: list[str] = field(default_factory=list)


def _game(
    lesson: Lesson, number: int, game: _Game, headers: Mapping[str, str]
) -> GameItem:
    subject = f"ZetaChess lesson {lesson.id!r}"
    if game.exercise is not None:
        subject += f" exercise {game.exercise.number}"
    start = position(game.fen, subject)
    root = MoveNode(san=None)
    comment = paragraphs(*game.leading)
    side = start.turn
    if game.board is not None:
        draw(root, game.board.arrows, game.board.squares, subject)
        side = chess.WHITE if game.board.white else chess.BLACK
    if game.exercise is not None:
        # Every line starts at the exercise's position, so one that shares its
        # first moves with the mainline branches off where they differ.
        for line in game.exercise.lines:
            node, board = root, start
            for move in line:
                node, board = play_uci(node, board, move, subject)
        comment = after_moves(root, comment, game.exercise.note)
    return GameItem(
        headers={
            "Event": lesson.name,
            "Site": SITE,
            "Round": str(number),
            **players(lesson.name, side),
            "ZetaChessLessonId": lesson.id,
            **headers,
        },
        starting_fen=game.fen,
        comment=after_moves(root, comment, *game.trailing),
        root=root,
    )


def lesson_games(
    lesson: Lesson, headers: Mapping[str, str], preface: Sequence[str] = ()
) -> list[GameItem]:
    """A lesson's games, its board first, then one per exercise with a board."""
    games: list[_Game] = []
    leading = [*preface, lesson.summary, *lesson.paragraphs]
    if lesson.board is not None:
        games.append(
            _Game(
                lesson.board.fen, [*leading, lesson.board.caption], board=lesson.board
            )
        )
        leading = []
    for exercise in lesson.exercises:
        if exercise.fen is None:
            (games[-1].trailing if games else leading).extend(exercise.text)
        else:
            games.append(_Game(exercise.fen, [*leading, *exercise.text], exercise))
            leading = []
    if not games:
        games.append(_Game(chess.STARTING_FEN, leading))
    return [_game(lesson, n, game, headers) for n, game in enumerate(games, start=1)]


def lesson_pgn(
    collection: Collection,
    lesson: Lesson,
    headers: Mapping[str, str],
    preface: Sequence[str] = (),
) -> str:
    """A lesson's file: ``preface`` opens it, ``headers`` add to every game's."""
    return "\n\n".join(
        game_to_pgn(collection, game) for game in lesson_games(lesson, headers, preface)
    )
