"""The one-square lesson (``bir-kare-fark``) and the file it makes.

The lesson is boards of king and pawn endings, a few for each pawn with a
king moved between them, and the question which moves still win. The app
lists every legal move as a button; once one is picked and checked, it says
whether it keeps the win, why (the position's explanation), and for a move
that does not, plays Black's reply that saves the draw. The script has it
all, in Turkish, with the app's verdicts worked out per move: which win, the
reply that refutes the others, the replies that save Black, the stalemates.

A position is a game: the first winning move is the mainline, with the app's
verdict and the explanation after it; every other move is a variation with
its verdict, and a losing move is followed by the saving reply. The app's
lines naming the winning moves again are left out: the variations show them.
The lesson also has adaptive positions, asked only of members in an
experiment (``/api/me``'s ``counterexample``), which are left out too.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import chess

from ...core.models import Collection, GameItem, MoveNode
from ...core.pgn import game_to_pgn
from .bundle import App
from .pgn import SITE, paragraphs, play_uci, players, position
from .values import Unreadable, obj, objects, optional_texts, string, text


@dataclass(frozen=True)
class Choice:
    move: str  # UCI
    wins: bool
    verdict: str  # what the app says once the move is picked
    reply: str = ""  # UCI: Black's reply that saves the draw
    saves: str = ""  # every reply that saves Black, when there is more than one


@dataclass(frozen=True)
class Position:
    fen: str
    prompt: str
    explanation: str
    choices: tuple[Choice, ...]


@dataclass(frozen=True)
class OneSquare:
    id: str
    name: str
    summary: str
    intro: str
    positions: tuple[Position, ...]


def _choice(raw: dict[str, Any], app: App, what: str) -> Choice:
    move = text(raw.get("uci"), f"one of {what}'s moves")
    san = text(raw.get("san"), f"{what}'s {move}")
    if raw.get("wins") is True:
        return Choice(move, True, app.phrase("Doğru! {move} kazancı korur.", move=san))
    if raw.get("stalemate") is True:
        sentence = (
            "{move} kazancı kaçırıyor: siyahın yasal hamlesi kalmıyor. "
            "Bu pat, yani beraberlik."
        )
        return Choice(move, False, app.phrase(sentence, move=san))
    if raw.get("refute") is None:
        raise Unreadable(f"{what}'s {san} names no reply")
    refute = obj(raw["refute"], f"{what}'s reply to {san}")
    saves = optional_texts(raw.get("saves"), f"{what}'s saving replies to {san}")
    return Choice(
        move,
        False,
        app.phrase(
            "{move} kazancı kaçırıyor. Siyah {reply} oynar ve beraberliği kurtarır.",
            move=san,
            reply=text(refute.get("san"), f"{what}'s reply to {san}"),
        ),
        reply=text(refute.get("uci"), f"{what}'s reply to {san}"),
        saves=(
            app.phrase("Siyahın kurtaran cevapları: {moves}.", moves=", ".join(saves))
            if len(saves) > 1
            else ""
        ),
    )


def read_one_square(raw: Any, app: App) -> OneSquare:
    """The lesson as the script has it, in English."""
    data = obj(raw, "the ZetaChess one-square lesson")
    lesson_id = text(data.get("id"), "the ZetaChess one-square lesson's id")
    subject = f"ZetaChess lesson {lesson_id!r}"
    positions = []
    for number, position_raw in enumerate(
        objects(data.get("positions"), f"{subject}'s positions"), start=1
    ):
        what = f"{subject} position {number}"
        choices = tuple(
            _choice(choice, app, what)
            for choice in objects(position_raw.get("moves"), f"{what}'s moves")
        )
        if not any(choice.wins for choice in choices):
            raise Unreadable(f"{what} has no winning move")
        positions.append(
            Position(
                fen=text(position_raw.get("fen"), f"{what}'s position"),
                prompt=text(
                    position_raw.get("prompt"), f"{what}'s prompt", app.english
                ),
                explanation=string(
                    position_raw.get("explain"), f"{what}'s explanation", app.english
                ),
                choices=choices,
            )
        )
    return OneSquare(
        id=lesson_id,
        name=text(data.get("name"), f"{subject}'s name", app.english),
        summary=string(data.get("summary"), f"{subject}'s summary", app.english),
        intro=string(data.get("intro"), f"{subject}'s intro", app.english),
        positions=tuple(positions),
    )


def _game(
    lesson: OneSquare, number: int, at: Position, headers: Mapping[str, str]
) -> GameItem:
    subject = f"ZetaChess lesson {lesson.id!r} position {number}"
    start = position(at.fen, subject)
    root = MoveNode(san=None)
    best = next(choice for choice in at.choices if choice.wins)
    for choice in (best, *(choice for choice in at.choices if choice is not best)):
        node, board = play_uci(root, start, choice.move, subject)
        node.post_comment = paragraphs(
            choice.verdict, at.explanation if choice is best else ""
        )
        if choice.reply:
            reply, _ = play_uci(node, board, choice.reply, subject)
            reply.post_comment = choice.saves
    leading = (lesson.summary, lesson.intro) if number == 1 else ()
    return GameItem(
        headers={
            "Event": lesson.name,
            "Site": SITE,
            "Round": str(number),
            **players(lesson.name, chess.WHITE),
            "ZetaChessLessonId": lesson.id,
            **headers,
        },
        starting_fen=at.fen,
        comment=paragraphs(*leading, at.prompt),
        root=root,
    )


def one_square_pgn(
    collection: Collection, lesson: OneSquare, headers: Mapping[str, str]
) -> str:
    """The lesson's file; ``headers`` add to every game's."""
    return "\n\n".join(
        game_to_pgn(collection, _game(lesson, number, at, headers))
        for number, at in enumerate(lesson.positions, start=1)
    )
