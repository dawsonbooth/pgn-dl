"""chessmind.ai as a pgn-dl source.

ChessMind is a single-page app over a JSON API. The API answers visitors with
most of the content left out; that part needs `pgn-dl login chessmind` and an
account that has it.

The commands do not cover the middlegame exercises, the articles and reference
pages, the e-books or the video courses.
"""

from ...core.declaration import ExtractorDeclaration, SourceDeclaration
from ...core.registry import register_declaration
from .auth import login
from .endgame_training import EndgameTrainingExtractor
from .opening_courses import OpeningCoursesExtractor
from .positional_puzzles import PositionalPuzzlesExtractor

_OPENING_COURSES_HELP = """
Download a ChessMind opening course into PGN files.

Give the course's URL or slug. Each line of the course is one file, its moves
with the coach's comments and each side's plans in the pawn structures it
reaches.

The first line of a course needs no account. For the rest, sign in with
`pgn-dl login chessmind` as an account that has the course.
"""

_POSITIONAL_PUZZLES_HELP = """
Download ChessMind's positional puzzles into PGN files.

Each puzzle is one file: the position, what to find in it, and the solution
with its comments and sidelines. Its headers are those of the game it comes
from, when the site names one. A single puzzle's URL also downloads every
puzzle.

The first puzzles need no account. For the rest, sign in with
`pgn-dl login chessmind` as an account that has them.
"""

_ENDGAME_TRAINING_HELP = """
Download an endgame lesson into PGN files (requires `pgn-dl login chessmind`).

Give the lesson's URL or slug. Each lesson is one file: the position and its
task, any key idea and introduction, and the solution with its comments,
sidelines and drawings.

Downloading a lesson may count as opening it, and a free account can open only
a few.
"""

declaration = SourceDeclaration(
    label="chessmind.ai",
    login=login,
    extractors=(
        ExtractorDeclaration(
            extractor=OpeningCoursesExtractor,
            target_name="target",
            target_help="Course URL or slug",
            help=_OPENING_COURSES_HELP,
        ),
        ExtractorDeclaration(
            extractor=PositionalPuzzlesExtractor,
            target_name="url",
            target_help="https://chessmind.ai/positional-puzzles",
            help=_POSITIONAL_PUZZLES_HELP,
        ),
        ExtractorDeclaration(
            extractor=EndgameTrainingExtractor,
            target_name="target",
            target_help="Lesson URL or slug",
            help=_ENDGAME_TRAINING_HELP,
        ),
    ),
)
register_declaration(declaration)

__all__ = [
    "EndgameTrainingExtractor",
    "OpeningCoursesExtractor",
    "PositionalPuzzlesExtractor",
    "declaration",
    "login",
]
