"""chesstyle.net as a pgn-dl source.

Chesstyle is a single-page app with its curriculum, opening courses and concept
reference compiled into its public JavaScript, so none of them needs a login.
"""

from ...core.declaration import ExtractorDeclaration, SourceDeclaration
from ...core.registry import register_declaration
from .concepts import ConceptsExtractor
from .curriculum import CurriculumExtractor
from .opening_courses import OpeningCoursesExtractor

_CURRICULUM_HELP = """
Download a lesson of the Chesstyle curriculum into PGN files. No login needed.

Give the lesson's URL or id. Each lesson is one file, in a directory per stage,
with a game for each step that has a board: the lesson's text, the lines it
plays out, the moves it asks for with their hints and explanations, and its
questions with their answers.
"""

_OPENING_COURSES_HELP = """
Download a Chesstyle opening course into PGN files. No login needed.

Give the course's URL or id. Each line of the course is one file, its moves
with the coach's notes and tips.
"""

_CONCEPTS_HELP = """
Download a concept from Chesstyle's concept reference into PGN files. No login
needed.

Give the concept's URL or slug. Each concept is one file, numbered in the
site's order: a game of its board with the concept page's text, then a game for
each of its practice positions.
"""

declaration = SourceDeclaration(
    label="chesstyle.net",
    extractors=(
        ExtractorDeclaration(
            extractor=CurriculumExtractor,
            target_name="target",
            target_help="Lesson URL or id",
            help=_CURRICULUM_HELP,
        ),
        ExtractorDeclaration(
            extractor=OpeningCoursesExtractor,
            target_name="target",
            target_help="Course URL or id",
            help=_OPENING_COURSES_HELP,
        ),
        ExtractorDeclaration(
            extractor=ConceptsExtractor,
            target_name="target",
            target_help="Concept URL or slug",
            help=_CONCEPTS_HELP,
        ),
    ),
)
register_declaration(declaration)

__all__ = [
    "ConceptsExtractor",
    "CurriculumExtractor",
    "OpeningCoursesExtractor",
    "declaration",
]
