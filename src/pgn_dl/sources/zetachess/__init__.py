"""zetachess.com as a pgn-dl source.

ZetaChess is a single-page app whose address never names what it shows. Most
of its curated material is compiled into its public script, in Turkish with
an English table; the rest comes from its API in English. Every kind needs
`pgn-dl login zetachess`. A kind the app keeps for Premium members also needs
an account with Premium, and Brilliant moves needs one with Premium or
Ad-free.
"""

from ...core.declaration import ExtractorDeclaration, SourceDeclaration
from ...core.registry import register_declaration
from .auth import login
from .brilliant_moves import BrilliantMovesExtractor
from .dictionary import PrinciplesExtractor, TrapsExtractor
from .library import (
    AdvancedTacticsExtractor,
    EndgameExtractor,
    MiddlegameExtractor,
    StartChessExtractor,
)
from .narrated_games import NarratedGamesExtractor
from .principle_lessons import PrincipleLessonsExtractor

_START_CHESS_HELP = """
Download a Start chess lesson into PGN files (requires
`pgn-dl login zetachess`).

Give the lesson's id or English name. Each lesson is one file, in a directory
per unit: its unit's heading and summary and the lesson's text, then a game
for each exercise with the moves it accepts and its explanation, and its
questions with their answers.
"""

_MIDDLEGAME_HELP = """
Download a Middlegame lesson into PGN files (requires
`pgn-dl login zetachess`).

Give the lesson's id or English name; sign in as an account with Premium. Each
lesson is one file: the lesson's text, then a game for each exercise with the
moves it accepts and its explanation, and its questions with their answers.
"""

_ENDGAME_HELP = """
Download an Endgame lesson into PGN files (requires
`pgn-dl login zetachess`).

Give the lesson's id or English name; sign in as an account with Premium. Each
lesson is one file, in a directory for the basic lessons or the advanced
endgames. A basic lesson is a game of its board with its text, and the
one-square lesson a game for each position, every move with the app's verdict
on it. An advanced endgame is its text, then a game for each exercise with the
moves it accepts and its explanation, and its questions with their answers.
"""

_ADVANCED_TACTICS_HELP = """
Download an Advanced tactics lesson into PGN files
(requires `pgn-dl login zetachess`).

Give the lesson's id or English name; sign in as an account with Premium. Each
lesson is one file: the lesson's text, then a game for each exercise with the
moves it accepts and its explanation, and its questions with their answers.
"""

_BRILLIANT_MOVES_HELP = """
Download a Brilliant moves puzzle into PGN files
(requires `pgn-dl login zetachess`).

Give the puzzle's id (its number in the app's order) or its game's English
title; sign in as an account with Premium or Ad-free. Each puzzle is one file:
the topic's card on what a brilliant move is and the position before a
master's sacrifice, then the sacrifice with the app's note on it and up to
eight half-moves of the game after it.
"""

_PRINCIPLE_LESSONS_HELP = """
Download a principle lesson into PGN files (requires
`pgn-dl login zetachess`).

Give the lesson's id or English name; sign in as an account with Premium that
has a chess account set up in the app. Each lesson is one file: the
principle's board with the reasons why and what to do instead, then a game for
each exercise with the moves it accepts and its explanation, and its questions
with their answers.
"""

_PRINCIPLES_HELP = """
Download a principle into PGN files (requires `pgn-dl login zetachess`).

Give the principle's id or English name, as the principles dictionary has it.
Each principle is one file, in a directory per group: its steps played out as
the app plays them, with their text.
"""

_TRAPS_HELP = """
Download a trap into PGN files (requires `pgn-dl login zetachess`).

Give the trap's id or English name, as the traps dictionary has it. Each
trap is one file, in a directory per group: the trap played out as the app
plays it, with how to avoid it and what to play when the opponent does not
fall for it.
"""

_NARRATED_GAMES_HELP = """
Download a narrated game into PGN files (requires `pgn-dl login zetachess`).

Give the game's id or English title. Each game is one file: the whole game
with the app's narration after the moves it speaks at.
"""


declaration = SourceDeclaration(
    label="zetachess.com",
    login=login,
    extractors=(
        ExtractorDeclaration(
            extractor=StartChessExtractor,
            target_name="target",
            target_help="Lesson id or name",
            help=_START_CHESS_HELP,
        ),
        ExtractorDeclaration(
            extractor=MiddlegameExtractor,
            target_name="target",
            target_help="Lesson id or name",
            help=_MIDDLEGAME_HELP,
        ),
        ExtractorDeclaration(
            extractor=EndgameExtractor,
            target_name="target",
            target_help="Lesson id or name",
            help=_ENDGAME_HELP,
        ),
        ExtractorDeclaration(
            extractor=AdvancedTacticsExtractor,
            target_name="target",
            target_help="Lesson id or name",
            help=_ADVANCED_TACTICS_HELP,
        ),
        ExtractorDeclaration(
            extractor=BrilliantMovesExtractor,
            target_name="target",
            target_help="Puzzle id or title",
            help=_BRILLIANT_MOVES_HELP,
        ),
        ExtractorDeclaration(
            extractor=PrincipleLessonsExtractor,
            target_name="target",
            target_help="Lesson id or name",
            help=_PRINCIPLE_LESSONS_HELP,
        ),
        ExtractorDeclaration(
            extractor=PrinciplesExtractor,
            target_name="target",
            target_help="Principle id or name",
            help=_PRINCIPLES_HELP,
        ),
        ExtractorDeclaration(
            extractor=TrapsExtractor,
            target_name="target",
            target_help="Trap id or name",
            help=_TRAPS_HELP,
        ),
        ExtractorDeclaration(
            extractor=NarratedGamesExtractor,
            target_name="target",
            target_help="Game id or title",
            help=_NARRATED_GAMES_HELP,
        ),
    ),
)
register_declaration(declaration)

__all__ = [
    "AdvancedTacticsExtractor",
    "BrilliantMovesExtractor",
    "EndgameExtractor",
    "MiddlegameExtractor",
    "NarratedGamesExtractor",
    "PrincipleLessonsExtractor",
    "PrinciplesExtractor",
    "StartChessExtractor",
    "TrapsExtractor",
    "declaration",
    "login",
]
