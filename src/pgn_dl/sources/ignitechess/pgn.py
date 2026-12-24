"""What every IgniteChess game is made with: its site, player, text and moves."""

from __future__ import annotations

from dataclasses import dataclass, field

import chess
import chess.pgn

from ...core.fetch import FetchError
from ...core.pgn import comment_text, reexport_pgn

SITE = "ignitechess.com"


@dataclass
class Game:
    """A position, its moves as the site writes them, and the text around them."""

    fen: str
    before: list[str]  # paragraphs, before any move
    moves: str = ""  # PGN, without headers
    after: list[str] = field(default_factory=list)  # paragraphs, at the end of the game


def paragraphs(*parts: str) -> str:
    """Comment text, one paragraph per non-empty part."""
    return "\n\n".join(part for part in parts if part)


def game_pgn(game: Game, name: str, headers: dict[str, str], subject: str) -> str:
    """``game`` as PGN, with ``name`` on the side to move."""
    try:
        player = "White" if chess.Board(game.fen).turn == chess.WHITE else "Black"
    except ValueError:
        raise FetchError(f"{subject} has an unreadable position {game.fen!r}") from None

    def add_text(parsed: chess.pgn.Game) -> None:
        parsed.comment = comment_text(paragraphs(*game.before, parsed.comment))
        end = parsed.end()
        end.comment = comment_text(paragraphs(end.comment, *game.after))

    return reexport_pgn(
        f'[FEN "{game.fen}"]\n[SetUp "1"]\n\n{game.moves}',
        {"Site": SITE, player: name, **headers},
        subject=subject,
        error=FetchError,
        transform=add_text,
    )
