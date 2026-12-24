"""What every ChessMind game is made with: its site, text, players and moves."""

from __future__ import annotations

import re
from typing import Any

import chess

from ...core.models import MoveNode
from ...movetrainer import strip_html, strip_san

SITE = "chessmind.ai"

#: A course's title and the comments of courses and puzzles are written once per
#: language, each in a tag of its own. These are the languages besides English.
_OTHER_LANGUAGES = re.compile(
    r"<(CA|DE|ES|FR|ID|IT|KO|NL|PL|PT|RU|TR|VI|ZH)>.*?</\1>", re.DOTALL
)
#: Marks that the pages take out of a text: ChessBase's diagram, a line's first
#: new position, and the move that solves a puzzle.
_MARKS = re.compile(r"\[#\]|#NEW_FEN#|#SOLVED#")
#: A link to another endgame lesson: ``[Opposition I](#opposition-1#)``.
_LINK = re.compile(r"\[([^\[\]]+)\]\(#[a-z0-9-]+#\)")


def text(raw: str | None) -> str:
    """The English of a text the site wrote, without its markup.

    A puzzle's drawings are PGN already (``[%csl Rf4]``), and stay.
    """
    english = _MARKS.sub("", _OTHER_LANGUAGES.sub("", raw or ""))
    return strip_html(_LINK.sub(r"\1", english))


def players(name: str, color: chess.Color) -> dict[str, str]:
    """The player headers: ``name`` on the side the position is played from."""
    if color == chess.WHITE:
        return {"White": name, "Black": "?"}
    return {"White": "?", "Black": name}


def paragraphs(*parts: str) -> str:
    """Comment text, one paragraph per non-empty part."""
    return "\n\n".join(part for part in parts if part)


def move_node(printed: str, entry: dict[str, Any]) -> MoveNode:
    """The move ``printed`` with its glyphs, and what ``entry`` says about it."""
    san, nags = strip_san(printed)
    return MoveNode(
        san=san,
        nags=nags,
        pre_comment=text(entry.get("starting_comment")),
        post_comment=text(entry.get("comment")),
    )


def read_moves(moves: list[Any], node: MoveNode) -> None:
    """Add ``moves`` after ``node``, as opening courses and puzzles write them.

    A list among the moves is a line played instead of the move before it.
    """
    before: MoveNode | None = None
    for entry in moves:
        if isinstance(entry, list):
            if before is None:
                raise ValueError("a line has no move before it to replace")
            read_moves(entry, before)
            continue
        child = move_node(entry["printable_move"], entry)
        node.children.append(child)
        before, node = node, child
