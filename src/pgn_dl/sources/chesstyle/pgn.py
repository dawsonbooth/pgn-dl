"""What every Chesstyle game is made with: its site, players, comments and moves."""

from __future__ import annotations

import re

import chess

from ...core.fetch import FetchError
from ...core.models import MoveNode

SITE = "chesstyle.net"

_UCI = re.compile(r"[a-h][1-8][a-h][1-8][qrbn]?")


def players(name: str, color: chess.Color) -> dict[str, str]:
    """The player headers: ``name`` on the side the position is played from."""
    if color == chess.WHITE:
        return {"White": name, "Black": "?"}
    return {"White": "?", "Black": name}


def paragraphs(*parts: str) -> str:
    """Comment text, one paragraph per non-empty part."""
    return "\n\n".join(part for part in parts if part)


def position(fen: str, subject: str) -> chess.Board:
    """The board ``fen`` sets up; ``subject`` names what has it in a failure."""
    try:
        return chess.Board(fen)
    except ValueError:
        raise FetchError(f"{subject} has an unreadable position {fen!r}") from None


def play(
    node: MoveNode, board: chess.Board, move: str, subject: str
) -> tuple[MoveNode, chess.Board]:
    """``move``, in UCI or SAN, played from ``node``: the child it reaches, made if new.

    The site writes some lines in UCI and others in SAN, so each move is read as
    whichever it is.
    """
    try:
        found = (
            chess.Move.from_uci(move) if _UCI.fullmatch(move) else board.parse_san(move)
        )
    except ValueError:
        found = None
    if found is None or found not in board.legal_moves:
        raise FetchError(f"{subject} plays {move!r}, illegal in {board.fen()}")
    san = board.san(found)
    child = next((c for c in node.children if c.san == san), None)
    if child is None:
        child = MoveNode(san=san)
        node.children.append(child)
    after = board.copy(stack=False)
    after.push(found)
    return child, after


def after_moves(root: MoveNode, comment: str, *parts: str) -> str:
    """Put ``parts`` after the mainline's last move, and return the game comment.

    With no move to follow, ``parts`` end the game comment instead.
    """
    node = root
    while node.children:
        node = node.children[0]
    if node is root:
        return paragraphs(comment, *parts)
    node.post_comment = paragraphs(node.post_comment, *parts)
    return comment
