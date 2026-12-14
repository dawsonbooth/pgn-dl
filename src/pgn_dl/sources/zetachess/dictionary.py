"""The principles and traps dictionaries, and the files their entries make.

The two are one component in the app, each with a config: its entries, their
groups, the names of the phases a step belongs to, and a title. The configs
have one shape and are told apart by title; some of their parts are written
in place and some are named (``items:Ol``). The line under the title
describes the dictionary and counts the entries the member has read, and is
left out.

An entry is a term, a summary (and a trap's idea), and steps the app plays
one at a time on a board. Each step has a phase, which heads it (in the
principles: what it is, how it is done, why it matters, an example, what to
keep in mind), and text, and may set up a position (``fen``), play a move
(SAN), draw arrows and mark squares. Every trap also has a line for when the
opponent does not fall for it, which the app turns into steps of its own
before the first step on avoiding the trap: from the position before the move
that falls for it, a sentence saying so, the defense, the safe line and the
advice. They are built here as the app builds them, with the trap's risk, as
the app shows it beside them, and the checklist the app shows at the end of
practising the line. The line's evaluations, engine output, are left out.

An entry is one file, in a directory per group, read from the script only when
it is written. Its steps are replayed in order. A step's move is played with
the step's text after it; text without a move follows the last move, or leads
the game before any. The phase names head each game and each change of phase.
A step setting up another position starts a new game, unless the game has
shown that position, the step draws nothing before a move, and the move that
follows (its own or the next step's) is new at that position. That move is
then played there, as a variation unless the position ends a line. The step's
heading leads into the move, and so does the step's text when the move is the
next step's. Text before any board leads the first game that has one.

Readers of PGN, python-chess among them, take a comment before a move as the
previous move's, except where a variation starts. So text leading into any
other move ends the previous move's comment, or the game's.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from functools import partial
from typing import Any, ClassVar

import chess

from ...core.models import Collection, GameItem, MoveNode
from ...core.pgn import game_to_pgn
from .bundle import STRING, App, shape
from .client import Client, Member
from .pgn import SITE, draw, paragraphs, play_san, players, position
from .section import Item, SectionExtractor, Unnamed
from .values import (
    Unreadable,
    integer,
    obj,
    objects,
    optional_arrows,
    optional_text,
    optional_texts,
    string,
    text,
    texts,
)

#: A dictionary's config, as the build writes it.
CONFIG = r"\{items:[\w$]+,groups:"
_PARTS = {
    "items": shape("[{id:@,term:@,group:@,"),
    "groups": shape("[{id:@,name:@"),
    "title": STRING,
    "phaseNames": shape("{nedir:@"),
}
#: What a trap risks if the opponent does not fall for it, as the app says it.
_RISKS = {
    "low": "Güvenli tuzak",
    "medium": "Dikkat: düşmezse biraz geride kalırsın",
    "high": "Riskli tuzak: düşmezse açıkça geride kalırsın",
}
_FAILS = (
    "Peki rakip tuzağı görürse? Burada {fall} yerine {defense} oynarsa tuzak "
    "tutmaz. Şimdi ne yapacağına bakalım."
)


@dataclass(frozen=True)
class Dictionary:
    title: str  # the config's, in Turkish
    noun: str  # an entry, in messages
    header: str  # names an entry's id


PRINCIPLES = Dictionary("Prensip sözlüğü", "principle", "ZetaChessPrincipleId")
TRAPS = Dictionary("Tuzaklar sözlüğü", "trap", "ZetaChessTrapId")


@dataclass(frozen=True)
class Step:
    phase: str  # the phase's name, as the app heads the step
    text: str
    move: str | None = None  # SAN
    fen: str | None = None
    arrows: tuple[Sequence[object], ...] = ()  # (from, to, tone)
    squares: tuple[str, ...] = ()


@dataclass(frozen=True)
class Entry:
    id: str
    term: str
    group: str
    header: str
    subject: str  # the entry, in messages
    white: bool  # seen from White's side
    start: str
    opening: tuple[str, ...]  # what opens the first game: the summary, the idea
    steps: tuple[Step, ...]


def _step(
    raw: dict[str, Any], number: int, phases: dict[str, str], app: App, subject: str
) -> Step:
    what = f"{subject} step {number}"
    phase = raw.get("phase")
    if not isinstance(phase, str) or phase not in phases:
        raise Unreadable(f"{what} is of a phase pgn-dl does not know: {phase!r}")
    return Step(
        phase=phases[phase],
        text=string(raw.get("text"), f"{what}'s text", app.english),
        move=optional_text(raw.get("move"), f"{what}'s move") or None,
        fen=optional_text(raw.get("fen"), f"{what}'s position") or None,
        arrows=optional_arrows(raw.get("arrows"), f"{what}'s arrows"),
        squares=optional_texts(raw.get("squares"), f"{what}'s squares"),
    )


def _not_fallen(
    raw: Any, steps: list[Step], start: str, phase: str, app: App, subject: str
) -> tuple[str, list[Step]]:
    """A trap's defense, and its line for when the opponent sees the trap."""
    what = f"{subject}'s line if the opponent does not fall for it"
    data = obj(raw, what)
    at = integer(data.get("at"), f"{what}'s ply")
    # The example the line branches from is the entry's first run of moves,
    # from its start or a position set up before them.
    board, node = position(start, subject), MoveNode(san=None)
    before: list[chess.Board] = []
    played: list[str] = []
    for step in steps:
        if step.fen:
            if played:
                break
            board = position(step.fen, subject)
        if step.move:
            before.append(board)
            node, board = play_san(node, board, step.move, subject)
            played.append(node.san or "")
    if not 0 <= at < len(played):
        raise Unreadable(f"{subject} replaces a move its example line does not have")
    defense = text(data.get("defense"), f"{what}'s defense")
    risk = data.get("risk")
    if risk not in _RISKS:
        raise Unreadable(f"{what} has a risk pgn-dl does not know: {risk!r}")
    checklist = texts(data.get("checklist"), f"{what}'s checklist items", app.english)
    # The app also draws an arrow for the move that reached this position;
    # here the variation's place after that move shows it.
    line = [
        Step(
            phase,
            paragraphs(
                app.phrase(_RISKS[str(risk)]),
                app.phrase(_FAILS, fall=played[at], defense=defense),
            ),
            fen=before[at].fen(),
        ),
        Step(
            phase,
            string(data.get("defenseText"), f"{what}'s defense text", app.english),
            defense,
        ),
        *(
            Step(
                phase,
                string(step.get("text"), f"{what}'s text", app.english),
                text(step.get("move"), f"one of {what}'s moves"),
            )
            for step in objects(data.get("steps"), f"{what}'s moves")
        ),
        Step(phase, string(data.get("advice"), f"{what}'s advice", app.english)),
    ]
    if checklist:
        heading = app.phrase("Maçta denemeden önce")
        line.append(Step(phase, "\n".join((heading, *(f"• {i}" for i in checklist)))))
    return defense, line


def _entry(
    raw: dict[str, Any],
    app: App,
    dictionary: Dictionary,
    phases: dict[str, str],
    group: str,
) -> Entry:
    entry_id = text(raw.get("id"), f"a ZetaChess {dictionary.noun}'s id")
    subject = f"ZetaChess {dictionary.noun} {entry_id!r}"
    start = (
        optional_text(raw.get("start"), f"{subject}'s position") or chess.STARTING_FEN
    )
    read = [
        (s, _step(s, n, phases, app, subject))
        for n, s in enumerate(objects(raw.get("steps"), f"{subject}'s steps"), start=1)
    ]
    steps = [step for _, step in read]
    if raw.get("ifNotFall") is not None:
        if "dusmezse" not in phases:
            raise Unreadable(
                f"the ZetaChess {dictionary.noun}s dictionary names no phase 'dusmezse'"
            )
        defense, line = _not_fallen(
            raw["ifNotFall"], steps, start, phases["dusmezse"], app, subject
        )
        # As the app does: the line goes before the steps on avoiding the trap,
        # less those that play a move when the first of their moves is the
        # defense.
        moving = [s for s, _ in read if s.get("phase") == "kural" and s.get("move")]
        if moving and moving[0].get("move") == defense:
            read = [(s, step) for s, step in read if s not in moving]
        at = next(
            (i for i, (s, _) in enumerate(read) if s.get("phase") == "kural"), len(read)
        )
        steps = [step for _, step in read[:at]] + line + [step for _, step in read[at:]]
    summary = string(raw.get("summary"), f"{subject}'s summary", app.english)
    idea = optional_text(raw.get("idea"), f"{subject}'s idea", app.english)
    return Entry(
        id=entry_id,
        term=text(raw.get("term"), f"{subject}'s term", app.english),
        group=group,
        header=dictionary.header,
        subject=subject,
        white=raw.get("orientation") != "black",
        start=start,
        opening=(summary, *((app.phrase("Fikir"), idea) if idea else ())),
        steps=tuple(steps),
    )


def read_dictionary(app: App, dictionary: Dictionary) -> list[Item]:
    """The dictionary's entries, group by group, as the app lists them.

    An entry in a group the dictionary does not list is never shown, and is
    left out.
    """
    what = f"{dictionary.noun}s dictionary"
    config = app.object(CONFIG, what, _PARTS, title=dictionary.title)
    what = f"the ZetaChess {what}"
    phases = {
        key: text(name, f"{what}'s name for the phase {key!r}", app.english)
        for key, name in obj(config.get("phaseNames"), f"{what}'s phases").items()
    }
    raws = objects(config.get("items"), f"{what}'s entries")
    listed = []
    for group in objects(config.get("groups"), f"{what}'s groups"):
        group_id = text(group.get("id"), f"a group's id in {what}")
        name = text(group.get("name"), f"a group's name in {what}", app.english)
        for raw in raws:
            if raw.get("group") != group_id:
                continue
            entry_id = text(raw.get("id"), f"a ZetaChess {dictionary.noun}'s id")
            term = text(
                raw.get("term"),
                f"ZetaChess {dictionary.noun} {entry_id!r}'s term",
                app.english,
            )
            pgn = partial(_entry_file, raw, app, dictionary, phases, name)
            listed.append(Item(entry_id, term, pgn, name))
    return listed


@dataclass
class _Game:
    """A game of an entry while its steps are replayed."""

    start: str
    board: chess.Board
    comment: list[str]
    root: MoveNode = field(default_factory=lambda: MoveNode(san=None))
    #: Every position the game has shown, at the first node showing it.
    shown: dict[str, tuple[MoveNode, chess.Board]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.node = self.root
        self.shown[self.board.epd()] = (self.root, self.board)

    @property
    def bare(self) -> bool:
        """Whether the game shows nothing but its text."""
        return not (self.root.children or self.root.arrows or self.root.highlights)


def _branches(at: tuple[MoveNode, chess.Board], move: str) -> bool:
    """Whether ``move`` is new at ``at``: one the game has not played there."""
    node, board = at
    try:
        san = board.san(board.parse_san(move))
    except ValueError:
        return True  # play_san then fails, naming it illegal
    return all(child.san != san for child in node.children)


def _games(entry: Entry) -> list[_Game]:
    subject = entry.subject
    games: list[_Game] = []
    game = _Game(entry.start, position(entry.start, subject), list(entry.opening))
    phase = None
    lead = ""  # the text leading into a variation's first move
    for index, step in enumerate(entry.steps):
        heading = "" if step.phase == phase else step.phase
        phase = step.phase
        if step.fen is not None:
            board = position(step.fen, subject)
            if board.epd() != game.board.epd():
                back = game.shown.get(board.epd())
                after = entry.steps[index + 1] if index + 1 < len(entry.steps) else None
                following = step.move or (
                    after.move if after and after.fen is None else None
                )
                # A variation cannot show drawings before its first move.
                drawn = step.move is None and (step.arrows or step.squares)
                if back and following and not drawn and _branches(back, following):
                    game.node, game.board = back
                    if step.move is None:
                        lead = paragraphs(heading, step.text)
                        continue
                else:
                    carried = not games and game.bare
                    if not carried:
                        games.append(game)
                        heading = step.phase  # each game opens with its phase
                    game = _Game(step.fen, board, game.comment if carried else [])
        if step.move is not None:
            parent = game.node
            node, board = play_san(parent, game.board, step.move, subject)
            if node is not parent.children[0]:
                node.pre_comment = paragraphs(node.pre_comment, lead, heading)
            elif parent is game.root:
                game.comment += [lead, heading]
            else:
                parent.post_comment = paragraphs(parent.post_comment, lead, heading)
            node.post_comment = paragraphs(node.post_comment, step.text)
            lead = ""
            game.node, game.board = node, board
            game.shown.setdefault(board.epd(), (node, board))
        elif game.node is game.root:
            game.comment += [heading, step.text]
        else:
            game.node.post_comment = paragraphs(
                game.node.post_comment, heading, step.text
            )
        draw(game.node, step.arrows, step.squares, subject)
    games.append(game)
    return games


def _entry_file(
    raw: dict[str, Any],
    app: App,
    dictionary: Dictionary,
    phases: dict[str, str],
    group: str,
    collection: Collection,
) -> str:
    """An entry's file, the entry read as the script has it."""
    return entry_pgn(collection, _entry(raw, app, dictionary, phases, group))


def entry_pgn(collection: Collection, entry: Entry) -> str:
    """An entry's file: its games in the order the app shows their steps."""
    side = chess.WHITE if entry.white else chess.BLACK
    return "\n\n".join(
        game_to_pgn(
            collection,
            GameItem(
                headers={
                    "Event": entry.term,
                    "Site": SITE,
                    "Round": str(number),
                    **players(entry.term, side),
                    entry.header: entry.id,
                    "ZetaChessGroup": entry.group,
                },
                starting_fen=game.start,
                comment=paragraphs(*game.comment),
                root=game.root,
            ),
        )
        for number, game in enumerate(_games(entry), start=1)
    )


class _DictionaryExtractor(SectionExtractor):
    """One entry of a dictionary, by its id or its term."""

    dictionary: ClassVar[Dictionary]

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        return read_dictionary(app, self.dictionary)


class PrinciplesExtractor(_DictionaryExtractor):
    key = "zetachess:principles"
    title = "Principles dictionary"
    noun = "principle"
    dictionary = PRINCIPLES


class TrapsExtractor(_DictionaryExtractor):
    key = "zetachess:traps"
    title = "Traps dictionary"
    noun = "trap"
    dictionary = TRAPS
