"""ignitechess.com as a pgn-dl source.

The endgame course and the endgame drills are public pages, so neither needs a
login. Lessons and drills are JSON in the pages.
"""

from ...core.declaration import ExtractorDeclaration, SourceDeclaration
from ...core.registry import register_declaration
from .endgame_course import EndgameCourseExtractor
from .endgame_drills import EndgameDrillsExtractor

_ENDGAME_COURSE_HELP = """
Download a lesson of the Endgame Course into PGN files. No login needed.

Give the lesson's URL or slug. Each lesson is one file, in a directory per
rating band, with a game for each board, diagram and practice position. The
lesson's text, quiz and FAQ are in the games' comments.
"""

_ENDGAME_DRILLS_HELP = """
Download a category of the Endgame Drills into PGN files. No login needed.

Give the category's URL or slug. Each category is one file with a game per
drill, each with its goal: a win or a draw. The first game opens with the
category's description and guide.
"""

declaration = SourceDeclaration(
    label="ignitechess.com",
    extractors=(
        ExtractorDeclaration(
            extractor=EndgameCourseExtractor,
            target_name="target",
            target_help="Lesson URL or slug",
            help=_ENDGAME_COURSE_HELP,
        ),
        ExtractorDeclaration(
            extractor=EndgameDrillsExtractor,
            target_name="target",
            target_help="Category URL or slug",
            help=_ENDGAME_DRILLS_HELP,
        ),
    ),
)
register_declaration(declaration)

__all__ = ["EndgameCourseExtractor", "EndgameDrillsExtractor", "declaration"]
