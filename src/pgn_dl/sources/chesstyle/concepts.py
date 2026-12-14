"""Chesstyle's concept reference (chesstyle.net/learn/concept/<slug>).

The reference explains 56 ideas (the knight fork, outposts, the bishop pair,
...), each with a definition, why it matters, the signs that it is in a game,
the mistakes made with it, and a board. A concept page's "Drill this concept"
queues the practice positions filed under the concept: each a position, a
prompt, the solution with the reply, and the idea behind it. Both are compiled
into the site's scripts (see ``module.py``).

Each concept is one file, numbered in the site's order: a game of the concept's
board with its text, then a game per practice position in the order the drill
takes them, the prompt before the moves and the idea after them. For a concept
whose page shows no board, the first game is set at the standard position. A
position the site transcribed from a book says so after the idea, as the site
does.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import chess

from ...core.extractor import Extractor
from ...core.fetch import Fetcher, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef, MoveNode
from ...core.paths import slugify
from ...core.pgn import game_to_pgn
from ...javascript import ScriptError
from .bundle import find_chunk
from .module import Module, optional_string, string, strings
from .pgn import SITE, after_moves, paragraphs, play, players, position
from .urls import slug_from, under

#: The library page's name for the concepts.
COLLECTION_NAME = "Concept reference"
#: The chunk the concepts are compiled into, and a marker in its text.
STEM, MARKER = "learnConcepts", "conceptIds:["
#: The concepts, each made by a helper: ``[e({id:"knight-fork",slug:"...``.
CONCEPTS = re.compile(r'\[[\w$]+\(\{id:"[\w-]+",slug:"')
#: The practice positions: ``[{id:"practice-knight-fork-1",conceptIds:[...``.
PRACTICE = re.compile(r'\[\{id:"[\w-]+",conceptIds:\[')


@dataclass(frozen=True)
class Position:
    concepts: tuple[str, ...]  # the ids of the concepts it is filed under
    fen: str
    moves: tuple[str, ...]  # UCI or SAN: the solution, the reply and so on
    prompt: str
    idea: str
    source: str  # the book it is from, as the site credits it, or ""


@dataclass(frozen=True)
class Concept:
    id: str
    slug: str  # the concept page's address
    name: str
    category: str  # its id, such as "tactics", which the concept page prints
    summary: str
    definition: str
    importance: str
    signs: tuple[str, ...]
    mistakes: tuple[str, ...]
    fen: str  # the concept page's board, or "" when it shows none


def _source(raw: Any, what: str) -> str:
    """The site's line crediting the book a position is from, or ``""``."""
    if raw is None:
        return ""
    if not isinstance(raw, dict):
        raise ScriptError(f"{what}'s source is not an object")
    author = string(raw.get("author"), f"{what}'s credited author")
    book = string(raw.get("title"), f"{what}'s credited book")
    problem = raw.get("problem")
    if problem is not None and not isinstance(problem, (int, str)):
        raise ScriptError(f"{what}'s credited problem number is unreadable")
    number = f", #{problem}" if problem else ""
    return f"Source position: {author}, {book}{number}"


def _position(raw: Any) -> Position:
    if not isinstance(raw, dict):
        raise ScriptError("a practice position is not an object")
    what = f"Chesstyle practice position {string(raw.get('id'), 'a position id')!r}"
    moves = raw.get("moves")
    # The moves are a UCI string or, in the site's older shape, a list of SAN.
    if isinstance(moves, str):
        moves = moves.split()
    else:
        moves = strings(moves, f"{what}'s moves")
    if not moves:
        raise ScriptError(f"{what} has no moves")
    return Position(
        concepts=strings(raw.get("conceptIds"), f"{what}'s concepts"),
        fen=string(raw.get("fen"), f"{what}'s position"),
        moves=tuple(moves),
        # Positions in the site's older shape have no prompt, and their text
        # under other keys is not shown.
        prompt=optional_string(raw.get("prompt"), f"{what}'s prompt"),
        idea=optional_string(raw.get("explanation"), f"{what}'s idea"),
        source=_source(raw.get("source"), what),
    )


def _concept(raw: Any) -> Concept:
    if not isinstance(raw, dict):
        raise ScriptError("a concept is not an object")
    concept_id = string(raw.get("id"), "a concept's id")
    what = f"Chesstyle concept {concept_id!r}"
    return Concept(
        id=concept_id,
        slug=string(raw.get("slug"), f"{what}'s slug"),
        name=string(raw.get("name"), f"{what}'s name"),
        category=string(raw.get("category"), f"{what}'s category"),
        summary=optional_string(raw.get("shortDescription"), f"{what}'s summary"),
        definition=optional_string(raw.get("longDescription"), f"{what}'s definition"),
        importance=optional_string(raw.get("whyItMatters"), f"{what}'s importance"),
        signs=strings(raw.get("commonSigns"), f"{what}'s signs"),
        mistakes=strings(raw.get("commonMistakes"), f"{what}'s mistakes"),
        fen=optional_string(raw.get("exampleFen"), f"{what}'s board"),
    )


def read_concepts(script: str) -> tuple[list[Concept], list[Position]]:
    """Every concept and every practice position, each in the site's order."""
    module = Module(script)
    concepts = module.export(CONCEPTS, "the concept list")
    positions = module.export(PRACTICE, "the practice positions")
    if not isinstance(concepts, list) or not isinstance(positions, list):
        raise ScriptError("the concepts or the practice positions are not a list")
    return [_concept(raw) for raw in concepts], [_position(raw) for raw in positions]


async def fetch_concepts(fetcher: Fetcher) -> tuple[list[Concept], list[Position]]:
    return read_concepts(await find_chunk(fetcher, STEM, MARKER))


def _section(heading: str, body: str) -> str:
    """A heading over its text, or nothing when there is no text."""
    return paragraphs(heading, body) if body else ""


def _bullets(items: tuple[str, ...]) -> str:
    return "\n".join(f"- {item}" for item in items)


def _game(
    concept: Concept, number: int, fen: str, root: MoveNode, comment: str, subject: str
) -> GameItem:
    return GameItem(
        headers={
            "Event": concept.name,
            "Site": SITE,
            "Round": str(number),
            **players(concept.name, position(fen, subject).turn),
            "ChesstyleConceptId": concept.id,
            "ChesstyleCategory": concept.category,
        },
        starting_fen=fen,
        comment=comment,
        root=root,
    )


def concept_games(concept: Concept, positions: list[Position]) -> list[GameItem]:
    """The concept's board with its text, then its practice positions in order."""
    subject = f"Chesstyle concept {concept.id!r}"
    text = paragraphs(
        concept.summary,
        _section("Plain-English Definition", concept.definition),
        _section("Why It Matters", concept.importance),
        _section("Common Signs in Games", _bullets(concept.signs)),
        _section("Common Mistakes", _bullets(concept.mistakes)),
    )
    fen = concept.fen or chess.STARTING_FEN
    games = [_game(concept, 1, fen, MoveNode(san=None), text, subject)]
    drilled = [p for p in positions if concept.id in p.concepts]
    for number, practice in enumerate(drilled, start=2):
        where = f"{subject} practice position {number - 1}"
        root = node = MoveNode(san=None)
        board = position(practice.fen, where)
        for move in practice.moves:
            node, board = play(node, board, move, where)
        comment = after_moves(root, practice.prompt, practice.idea, practice.source)
        games.append(_game(concept, number, practice.fen, root, comment, where))
    return games


def concept_pgn(
    collection: Collection, concept: Concept, positions: list[Position]
) -> str:
    return "\n\n".join(
        game_to_pgn(collection, game) for game in concept_games(concept, positions)
    )


@dataclass
class _Context:
    collection: Collection
    concepts: dict[str, Concept]
    positions: list[Position]


class ConceptsExtractor(Extractor[_Context]):
    """The concept a URL or slug names."""

    key = "chesstyle:concepts"
    url_patterns = under("learn/concept")

    def __init__(self, target: str) -> None:
        super().__init__()
        self.slug = slug_from(target, "learn/concept", "concept")

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], _Context]:
        concepts, positions = await fetch_concepts(fetcher)
        # Numbered before filtering, so the number is the concept's place in
        # the whole reference.
        refs = [
            ItemRef(id=c.id, path=(f"{n:02d}-{slugify(c.slug)}",))
            for n, c in enumerate(concepts, start=1)
            if c.slug == self.slug
        ]
        if not refs:
            raise UnknownTarget(f"Chesstyle has no concept {self.slug!r}")
        collection = self.collection(
            slug=slugify(COLLECTION_NAME), name=COLLECTION_NAME
        )
        by_id = {c.id: c for c in concepts}
        return collection, refs, _Context(collection, by_id, positions)

    async def _fetch(
        self, context: _Context, fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        concept = context.concepts[ref.id]
        return GameItem(pgn=concept_pgn(context.collection, concept, context.positions))
