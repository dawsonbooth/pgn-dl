"""ChessMind's positional puzzles (chessmind.ai/positional-puzzles).

Each is a position, what to find in it, and the moves that solve it, with
comments and sidelines. Most name the game they come from, and a file has that
game's headers. One request returns every puzzle. A file is numbered by the
site's own number for the puzzle.

A visitor is served three, of which the page opens two. A run stops at the
third.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ...core.extractor import Extractor
from ...core.fetch import Fatal, Fetcher, FetchError
from ...core.models import Collection, GameItem, ItemRef, MoveNode
from ...core.paths import slugify
from ...core.pgn import known_site
from . import auth
from .client import Client
from .pgn import SITE, read_moves, text
from .urls import under

COLLECTION_NAME = "Positional Puzzles"

_URL = under("positional-puzzles")
_HEADERS = ("Event", "Site", "Date", "Round", "White", "Black", "Result")


@dataclass
class _Context:
    client: Client
    opened: dict[str, dict[str, Any]]


class PositionalPuzzlesExtractor(Extractor[_Context]):
    """The positional puzzles, one file per puzzle."""

    key = "chessmind:positional-puzzles"
    url_patterns = (_URL,)

    def __init__(self, target: str) -> None:
        super().__init__()
        if _URL.match(target.strip()) is None:
            raise ValueError(f"not the ChessMind Positional Puzzles URL: {target!r}")

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], _Context]:
        client = Client(fetcher, token=auth.saved_token())
        answer = await client.puzzles()
        puzzles = answer["positional_puzzles"]
        if not puzzles:
            raise FetchError("ChessMind returned no positional puzzles")
        refs = [
            ItemRef(
                id=p["internal_id"],
                path=(f"{p['id']:03d}-{slugify(p['internal_id'])}",),
            )
            for p in puzzles
        ]
        # A puzzle past the limit comes with its moves, but the page keeps it
        # locked, and so does pgn-dl.
        opened = {p["internal_id"]: p for p in puzzles[: answer["puzzle_limit"]]}
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        return collection, refs, _Context(client, opened)

    async def _fetch(
        self, context: _Context, fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        subject = f"ChessMind positional puzzle {ref.id}"
        if ref.id not in context.opened:
            raise Fatal(context.client.locked(subject))
        puzzle = context.opened[ref.id]
        game, moves = puzzle["headers"], puzzle["pgn"]
        if not moves:
            raise FetchError(f"{subject} has no moves")
        root = MoveNode(san=None)
        read_moves(moves, root)
        headers = {name: game[name] for name in _HEADERS}
        if headers["Event"] == headers["White"] == headers["Black"] == "?":
            headers["Event"] = f"Positional puzzle {puzzle['id']}"
        if not known_site(headers["Site"]):
            headers["Site"] = SITE
        for name in ("WhiteElo", "BlackElo"):
            if game[name].isdigit():  # "??" when the rating is not known
                headers[name] = game[name]
        return GameItem(
            headers={**headers, "ChessmindPuzzleId": ref.id},
            starting_fen=game["Fen"],
            comment=text(game["Comment"]),
            root=root,
        )
