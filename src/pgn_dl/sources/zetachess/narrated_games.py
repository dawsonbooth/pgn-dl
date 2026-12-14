"""ZetaChess's narrated games, and the files they make.

Famous games the app plays through, narrated aloud and in writing at the
moves where something happens. A story has the game's title, moves (SAN) and
opening, named in English and in Turkish, and engine figures. Its narration
is kept apart, under the story's id: segments, each at a ply, with text,
arrows and the mark of a brilliant move. The app uses a narration only when
all of its text has English, and otherwise tells the game from the story's
notes and engine figures; every game has an English narration. The Masters'
Sacrifices are left out: the app plays eleven of these games from a
sacrifice, with the same narration. Each also has a note and an engine's
verdict, but the app shows those only when the game has no narration at the
sacrifice, and all eleven have narration there. The line under the list's
title describes all the games and is left out too.

A game is one file, numbered in the app's order and read from the script only
when it is written: the whole game, though the app opens it at its first
narrated move or a little before, with each segment after the move it speaks
at, its arrows drawn, a brilliant move marked !!. Segments at one move are one
comment, with the first one's arrows, as the app shows them; before the first
move they are the game's comment. White and Black are named by the app's rule,
but from the title in English, where the app uses the Turkish: the title up to
its first comma, either side of the dash, less anything in parentheses. The
year in the title is the game's date.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import chess

from ...core.models import Collection, GameItem, MoveNode
from ...core.pgn import game_to_pgn
from .bundle import STRING, App, shape
from .client import Client, Member
from .pgn import BRILLIANT, SITE, draw, play_san, title_headers
from .section import Item, SectionExtractor, Unnamed
from .values import (
    Unreadable,
    integer,
    obj,
    objects,
    optional_arrows,
    optional_text,
    text,
    texts,
)

STORIES = shape("[{id:@,title:@,moves:@.split(")
SCRIPTS = r"\{(?:\.\.\.[\w$]+,)*(?:" + STRING + r"|[\w$]+):\{start:"


@dataclass(frozen=True)
class Segment:
    ply: int  # the move it follows, from 0; -1 before the first
    text: str
    arrows: tuple[Sequence[object], ...] = ()  # (from, to, tone)
    brilliant: bool = False


@dataclass(frozen=True)
class NarratedGame:
    id: str
    title: str
    moves: tuple[str, ...]
    opening: str
    #: ``None`` when the narration is not all in English.
    segments: tuple[Segment, ...] | None


def _segment(raw: dict[str, Any], number: int, app: App, subject: str) -> Segment:
    what = f"{subject}'s narration segment {number}"
    return Segment(
        ply=integer(raw.get("ply"), f"{what}'s ply"),
        text=text(raw.get("text"), f"{what}'s text", app.english),
        arrows=optional_arrows(raw.get("arrows"), f"{what}'s arrows"),
        brilliant=raw.get("brilliant") is True,
    )


def _narration(script: Any, app: App, subject: str) -> tuple[Segment, ...] | None:
    if script is None:
        return None
    raws = objects(
        obj(script, f"{subject}'s narration").get("segments"),
        f"{subject}'s narration segments",
    )
    said = [raw.get("text") for raw in raws]
    if not all(app.translates(line) for line in said if isinstance(line, str)):
        return None
    return tuple(
        _segment(raw, number, app, subject) for number, raw in enumerate(raws, start=1)
    )


def read_game(raw: dict[str, Any], app: App) -> NarratedGame:
    """A narrated game as the script has it, in English."""
    game_id = text(raw.get("id"), "a ZetaChess narrated game's id")
    subject = f"ZetaChess game {game_id!r}"
    scripts = obj(app.root(SCRIPTS, "narrations"), "the ZetaChess narrations")
    opening = obj(raw.get("opening") or {}, f"{subject}'s opening")
    turkish = opening.get("tr")
    return NarratedGame(
        id=game_id,
        title=text(raw.get("title"), f"{subject}'s title", app.english),
        moves=texts(raw.get("moves"), f"{subject}'s moves"),
        # The app names the opening in English when the table has it, else as
        # the story's English name does.
        opening=(
            text(turkish, f"{subject}'s opening", app.english)
            if isinstance(turkish, str) and app.translates(turkish)
            else optional_text(opening.get("name"), f"{subject}'s opening")
        ),
        segments=_narration(scripts.get(game_id), app, subject),
    )


def read_games(app: App) -> list[Item]:
    """The narrated games, in the app's order."""
    listed = []
    for raw in objects(
        app.find(STORIES, "narrated games"), "the ZetaChess narrated games"
    ):
        game_id = text(raw.get("id"), "a ZetaChess narrated game's id")
        title = text(
            raw.get("title"), f"ZetaChess game {game_id!r}'s title", app.english
        )
        listed.append(Item(game_id, title, partial(_game_file, raw, app)))
    return listed


def game_pgn(collection: Collection, game: NarratedGame) -> str:
    """The game's file, its narration after the moves it speaks at."""
    subject = f"ZetaChess game {game.id!r}"
    if game.segments is None:
        raise Unreadable(
            f"{subject} has no narration in English: the app tells it from notes "
            "and engine figures instead, which pgn-dl does not read"
        )
    root = MoveNode(san=None)
    node, board = root, chess.Board()
    nodes = []
    for move in game.moves:
        node, board = play_san(node, board, move, subject)
        nodes.append(node)
    spoken: dict[int, list[Segment]] = {}
    for segment in game.segments:
        if segment.ply >= len(nodes):
            raise Unreadable(
                f"{subject}'s narration speaks at ply {segment.ply}, past its last move"
            )
        if segment.ply < -1:
            raise Unreadable(
                f"{subject}'s narration speaks at ply {segment.ply}, before the game"
            )
        spoken.setdefault(segment.ply, []).append(segment)
    comment = ""
    for ply, segments in spoken.items():
        at = root if ply < 0 else nodes[ply]
        said = " ".join(segment.text for segment in segments)
        if at is root:
            comment = said
        else:
            at.post_comment = said
            if any(segment.brilliant for segment in segments):
                at.nags.append(BRILLIANT)
        draw(at, segments[0].arrows, (), subject)
    headers = {
        "Event": game.title,
        "Site": SITE,
        **title_headers(game.title),
        **({"Opening": game.opening} if game.opening else {}),
        "ZetaChessGameId": game.id,
    }
    return game_to_pgn(
        collection,
        GameItem(
            headers=headers, starting_fen=chess.STARTING_FEN, comment=comment, root=root
        ),
    )


def _game_file(raw: dict[str, Any], app: App, collection: Collection) -> str:
    """A game's file, the game read as the script has it."""
    return game_pgn(collection, read_game(raw, app))


class NarratedGamesExtractor(SectionExtractor):
    """A narrated game, by its id or its title."""

    key = "zetachess:narrated-games"
    title = "Narrated games"
    noun = "game"

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        return read_games(app)
