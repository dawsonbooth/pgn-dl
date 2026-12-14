"""The Brilliant moves topic's puzzles from masters' games, and the files they
make.

The library's Brilliant moves topic opens with a card on what a brilliant
move is: a definition and three tips. Under the heading "From the masters",
tagged "famous sacrifices", it shows seven puzzles from famous games, each the
game's title, its moves (SAN), the ply of a sacrifice in it and a note on the
sacrifice. The app sets up the position before the sacrifice and asks for it;
once it is played, the app shows the note and plays the game's next eight
half-moves, a number pgn-dl reads from the script. The topic's other puzzles,
from the member's own games and from the Lichess puzzle database, are left
out, as are that heading and its tag. The app gives these puzzles no id, and
two from one game share a title, so a puzzle's number in the app's order
serves as its id.

A puzzle is one file, read from the script only when it is written: the
position before the sacrifice with the card and the app's prompt, the
sacrifice marked !! with the note after it, then those half-moves, fewer where
the game ends sooner. The app heads a puzzle with the game's title, the move
number and the side to play, then the prompt; of these only the prompt is
written, as the headers and the position give the rest. White, Black and the
date come from the title, as for a narrated game. The app opens the topic to
members with Premium or Ad-free.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import chess

from ...core.models import Collection, GameItem, MoveNode
from ...core.pgn import game_to_pgn
from ...javascript import ScriptError
from .bundle import App, shape
from .client import Client, Member
from .pgn import BRILLIANT, SITE, paragraphs, play_san, title_headers
from .section import Item, SectionExtractor, Unnamed
from .values import Unreadable, integer, objects, string, text

#: ``[{title:`Légal – Saint Brie, Paris 1750 (Légal matı)`,moves:`e4 e5 …`,ply:8,``.
PUZZLES = shape("[{title:@,moves:@,ply:")
#: Where the app cuts the line it plays after a sacrifice from the game's
#: moves: ``line:r.slice(e.ply+1,e.ply+1+Zy)``, with ``Zy=8`` or ``8`` itself.
_LINE = r"line:[\w$]+\.slice\(([\w$]+)\.ply\+1,\1\.ply\+1\+([\w$]+)\)"
#: The topic's card: its heading, the two sentences of its paragraph and its
#: tips.
_HEADING = "Parlak hamle nedir?"
_DEFINITION = (
    (
        "Taşını bilerek verdiğin ve karşılığında daha fazlasını aldığın hamledir: "
        "mat, daha değerli bir taş ya da durdurulamayan bir saldırı."
    ),
    "İlk bakışta hata gibi görünür; güzelliği de buradadır.",
)
_TIPS = (
    (
        "Buradaki her bulmacanın ilk hamlesi gerçek bir taş fedasıdır: at, fil, "
        "kale ya da vezir."
    ),
    (
        '"Taşım gidiyor" diye vazgeçme. Rakip alırsa ne olur, almazsa ne olur; '
        "ikisini de hesapla."
    ),
    (
        "İpucu çoğu zaman rakip şahtadır: önce şahlara, sonra şahın çevresindeki "
        "savunuculara bak."
    ),
)
_PROMPT = "Ustanın fedasını bul."


@dataclass(frozen=True)
class Puzzle:
    number: int  # from 1, in the app's order
    title: str
    moves: tuple[str, ...]  # the whole game
    ply: int  # the sacrifice's, from 0
    note: str


def read_puzzle(raw: dict[str, Any], number: int, app: App) -> Puzzle:
    """A puzzle as the script has it, in English."""
    subject = f"ZetaChess puzzle {number}"
    moves = tuple(text(raw.get("moves"), f"{subject}'s move list").split(" "))
    ply = integer(raw.get("ply"), f"{subject}'s ply")
    if not 0 <= ply < len(moves):
        raise Unreadable(
            f"{subject}'s sacrifice, at ply {ply}, is not one of its moves"
        )
    return Puzzle(
        number=number,
        title=text(raw.get("title"), f"{subject}'s title", app.english),
        moves=moves,
        ply=ply,
        note=string(raw.get("note"), f"{subject}'s note", app.english),
    )


def read_puzzles(app: App) -> list[Item]:
    """The puzzles, in the app's order."""
    listed = []
    for number, raw in enumerate(
        objects(
            app.find(PUZZLES, "brilliant-move puzzles"),
            "the ZetaChess brilliant-move puzzles",
        ),
        start=1,
    ):
        title = text(
            raw.get("title"), f"ZetaChess puzzle {number}'s title", app.english
        )
        listed.append(Item(str(number), title, partial(_puzzle_file, raw, number, app)))
    return listed


def _line(app: App) -> int:
    """How many of the game's half-moves the app plays after the sacrifice."""
    found = {length for _, length in re.findall(_LINE, app.script)}
    if len(found) != 1:
        raise ScriptError(
            "the ZetaChess script does not cut the line after a sacrifice as "
            "pgn-dl reads it; the site has changed"
        )
    length = found.pop()
    if length.isdigit():
        return int(length)
    what = "line length after a sacrifice"
    return integer(app.declared(length, r"\d", what), f"the ZetaChess {what}")


def _card(app: App) -> tuple[str, ...]:
    """The topic's card in English: the heading, the paragraph, the tips."""
    return (
        app.phrase(_HEADING),
        " ".join(app.phrase(sentence) for sentence in _DEFINITION),
        *(f"• {app.phrase(tip)}" for tip in _TIPS),
    )


def puzzle_pgn(collection: Collection, puzzle: Puzzle, comment: str, line: int) -> str:
    """The puzzle's file: ``comment``, the sacrifice, up to ``line`` half-moves."""
    subject = f"ZetaChess puzzle {puzzle.number}"
    # The app replays the whole game to set the puzzle up, so a move it cannot
    # play fails the puzzle wherever it is.
    before = []
    node, board = MoveNode(san=None), chess.Board()
    for move in puzzle.moves:
        before.append(board)
        node, board = play_san(node, board, move, subject)
    start = before[puzzle.ply]
    root = MoveNode(san=None)
    node, board = root, start
    for move in puzzle.moves[puzzle.ply : puzzle.ply + 1 + line]:
        node, board = play_san(node, board, move, subject)
    sacrifice = root.children[0]
    sacrifice.nags.append(BRILLIANT)
    sacrifice.post_comment = puzzle.note
    headers = {
        "Event": puzzle.title,
        "Site": SITE,
        **title_headers(puzzle.title),
        "ZetaChessPuzzle": str(puzzle.number),
    }
    return game_to_pgn(
        collection,
        GameItem(headers=headers, starting_fen=start.fen(), comment=comment, root=root),
    )


def _puzzle_file(
    raw: dict[str, Any], number: int, app: App, collection: Collection
) -> str:
    """A puzzle's file, the puzzle read as the script has it."""
    puzzle = read_puzzle(raw, number, app)
    comment = paragraphs(*_card(app), app.phrase(_PROMPT))
    return puzzle_pgn(collection, puzzle, comment, _line(app))


class BrilliantMovesExtractor(SectionExtractor):
    """A Brilliant moves puzzle, by its number or its game's title."""

    key = "zetachess:brilliant-moves"
    title = "Brilliant moves"
    noun = "puzzle"
    plans = ("Premium", "Ad-free")

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        return read_puzzles(app)
