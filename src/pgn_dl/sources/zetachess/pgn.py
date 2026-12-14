"""What every ZetaChess game is made with: its site, date and players,
comments, moves and drawings.

The app draws arrows in three tones, good, bad and other, in green, red and
amber, and marks squares in teal. PGN's drawing commands have green, red,
yellow and blue: the tones are drawn in the nearest, green, red and yellow,
and marked squares in green.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

import chess

from ...core.models import Arrow, Highlight, MoveNode
from .values import Unreadable

SITE = "zetachess.com"

#: A move in UCI, the promotion named or not.
UCI = re.compile(r"[a-h][1-8][a-h][1-8][qrbn]?")
#: ``!!``, as a NAG.
BRILLIANT = 3
_TONES = {"good": "green", "bad": "red", "other": "yellow"}
_YEAR = re.compile(r"\b\d{4}\b")
_ASIDE = re.compile(r"\(.*\)")


def players(name: str, color: chess.Color) -> dict[str, str]:
    """The player headers: ``name`` on the side the position is played from."""
    if color == chess.WHITE:
        return {"White": name, "Black": "?"}
    return {"White": "?", "Black": name}


def title_headers(title: str) -> dict[str, str]:
    """A famous game's date and players, read from its title."""
    names = [
        _ASIDE.sub("", name, count=1).strip()
        for name in title.split(",")[0].split(" – ")
    ]
    years = _YEAR.findall(title)
    return {
        "Date": f"{years[-1]}.??.??" if years else "????.??.??",
        "White": names[0] or "?",
        "Black": (names[1] if len(names) > 1 else "") or "?",
    }


def paragraphs(*parts: str) -> str:
    """Comment text, one paragraph per non-empty part."""
    return "\n\n".join(part for part in parts if part)


def position(fen: str, subject: str) -> chess.Board:
    """The board ``fen`` sets up; ``subject`` names what has it in a failure."""
    try:
        return chess.Board(fen)
    except ValueError:
        raise Unreadable(f"{subject} has an unreadable position {fen!r}") from None


def play_san(
    node: MoveNode, board: chess.Board, move: str, subject: str
) -> tuple[MoveNode, chess.Board]:
    """``move``, in SAN, played from ``node``: the child it reaches, made if new."""
    try:
        found = board.parse_san(move)
    except ValueError:
        raise Unreadable(
            f"{subject} plays {move!r}, illegal in {board.fen()}"
        ) from None
    return _child(node, board, found)


def play_uci(
    node: MoveNode, board: chess.Board, move: str, subject: str
) -> tuple[MoveNode, chess.Board]:
    """``move``, in UCI, played from ``node``: the child it reaches, made if new.

    A move to the last rank with no promotion named becomes a queen, as the app
    makes it.
    """
    try:
        found = chess.Move.from_uci(move) if UCI.fullmatch(move) else None
    except ValueError:
        found = None
    if found is None:
        raise Unreadable(f"{subject} plays {move!r}, which is not a move in UCI")
    if (
        found.promotion is None
        and board.piece_type_at(found.from_square) == chess.PAWN
        and chess.square_rank(found.to_square) in (0, 7)
    ):
        found = chess.Move(found.from_square, found.to_square, chess.QUEEN)
    if found not in board.legal_moves:
        raise Unreadable(f"{subject} plays {move!r}, illegal in {board.fen()}")
    return _child(node, board, found)


def _child(
    node: MoveNode, board: chess.Board, move: chess.Move
) -> tuple[MoveNode, chess.Board]:
    san = board.san(move)
    child = next((c for c in node.children if c.san == san), None)
    if child is None:
        child = MoveNode(san=san)
        node.children.append(child)
    after = board.copy(stack=False)
    after.push(move)
    return child, after


def _square(name: object, subject: str) -> str:
    if not isinstance(name, str) or name not in chess.SQUARE_NAMES:
        raise Unreadable(f"{subject} draws on {name!r}, which is not a square")
    return name


def _tone(tone: object, subject: str) -> str:
    if not isinstance(tone, str) or tone not in _TONES:
        raise Unreadable(
            f"{subject} draws an arrow in a tone pgn-dl does not know: {tone!r}"
        )
    return _TONES[tone]


def arrows(drawn: Iterable[Sequence[object]], subject: str) -> list[Arrow]:
    """Arrows drawn as ``(from, to, tone)``, in the colours of their tones."""
    return [
        Arrow(_square(start, subject), _square(end, subject), _tone(tone, subject))
        for start, end, tone in drawn
    ]


def squares(names: Iterable[object], subject: str) -> list[Highlight]:
    """Squares the app marks, in green."""
    return [Highlight(_square(name, subject), "green") for name in names]


def draw(
    node: MoveNode,
    drawn: Iterable[Sequence[object]],
    marked: Iterable[object],
    subject: str,
) -> None:
    """Add arrows and marked squares to ``node``, each drawing once."""
    for arrow in arrows(drawn, subject):
        if arrow not in node.arrows:
            node.arrows.append(arrow)
    for square in squares(marked, subject):
        if square not in node.highlights:
            node.highlights.append(square)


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
