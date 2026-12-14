"""Opening courses: read from their chunk, each line written as a game of its
moves with the coach's notes.

The chunk is a miniature in the live minified format: imports, the site's own
functions around the course list, and a list of modes after it. Courses, moves
and text are invented. Nothing is captured.
"""

from __future__ import annotations

import chess
import chess.pgn
import pytest

from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.models import Collection
from pgn_dl.core.pgn import game_to_pgn
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.chesstyle.opening_courses import (
    STEM,
    Course,
    Note,
    OpeningCoursesExtractor,
    line_game,
    read_courses,
)

from .conftest import ROOT, SiteFetcher, games, site

MODULE = (
    'import{r as B,j as O}from"./react-vendor-C44ieR8b.js";'
    'import{C as Q}from"./chess-vendor-Bk7btmKx.js";'
    "function $(e){return e.lines.length}"
    'const v=[{id:"italian-game",name:"Italian Game",subtitle:"Bishop to c4, eyes on '
    'f7.",side:"white",family:"Open Game",estimatedMinutes:18,description:"No page '
    'shows this.",lines:[{id:"giuoco-piano",name:"Giuoco Piano",'
    'moves:"e2e4 e7e5 g1f3 b8c6 f1c4 f8c5",annotations:{0:{move:"e4",'
    'text:"Take the centre.",tip:"Open lines for the bishop."},4:{move:"Bc4",'
    'text:"The bishop eyes f7."}},keyIdea:`No page shows this either.`,'
    'traps:[{name:"A trap",moves:"e2e4",description:"Nor this."}]},'
    '{id:"two-knights",name:"Two Knights",moves:"e2e4 e7e5 g1f3 b8c6 f1c4 g8f6",'
    'annotations:{5:{move:"Nf6",text:"Black hits e4 at once."}}}]},'
    '{id:"caro-kann",name:"Caro-Kann Defense",subtitle:"Solid as a rock.",'
    'side:"black",lines:[{id:"advance",name:"Advance Variation",'
    'moves:"e2e4 c7c6 d2d4 d7d5 e4e5 c8f5",annotations:{5:{move:"Bf5",'
    'text:"The bishop gets out before e6 shuts it in."}}}]}];'
    "function g(e){return v.find(t=>t.id===e)}"
    'const N=3,m=e=>e*2,z=[{id:"learn",label:"Learn"},{id:"drill",label:"Drill"}];'
    "export{v as O,g as h,z as l};"
)

COLLECTION = Collection("chesstyle", "opening-courses", "italian-game", "Italian Game")


def courses(script: str = MODULE) -> list[Course]:
    return read_courses(script)


def written(number: int, course: int = 0, script: str = MODULE) -> chess.pgn.Game:
    """A line as the file the extractor writes, read back."""
    [game] = games(game_to_pgn(COLLECTION, line_game(courses(script)[course], number)))
    return game


def test_the_courses_are_read_in_the_site_s_order() -> None:
    assert [
        (c.id, c.name, c.subtitle, c.side, [line.name for line in c.lines])
        for c in courses()
    ] == [
        (
            "italian-game",
            "Italian Game",
            "Bishop to c4, eyes on f7.",
            chess.WHITE,
            ["Giuoco Piano", "Two Knights"],
        ),
        (
            "caro-kann",
            "Caro-Kann Defense",
            "Solid as a rock.",
            chess.BLACK,
            ["Advance Variation"],
        ),
    ]


def test_a_line_s_notes_are_read_by_the_move_they_follow() -> None:
    line = courses()[0].lines[0]
    assert line.moves == ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5")
    assert line.notes == {
        0: Note("e4", "Take the centre.", "Open lines for the bishop."),
        4: Note("Bc4", "The bishop eyes f7.", ""),
    }


def test_each_line_is_a_game_named_for_it_with_the_course_on_its_side() -> None:
    assert dict(written(1).headers) == {
        "Event": "Giuoco Piano",
        "Site": "chesstyle.net",
        "Date": "????.??.??",
        "Round": "?",
        "White": "Italian Game",
        "Black": "?",
        "Result": "*",
        "ChesstyleCourse": "Italian Game",
        "ChesstyleCourseId": "italian-game",
    }
    black = written(1, course=1)
    assert (black.headers["White"], black.headers["Black"]) == (
        "?",
        "Caro-Kann Defense",
    )


def test_each_note_follows_its_move_with_its_tip_after() -> None:
    nodes = list(written(1).mainline())
    assert [node.san() for node in nodes] == ["e4", "e5", "Nf3", "Nc6", "Bc4", "Bc5"]
    assert [node.comment for node in nodes] == [
        "Take the centre.\n\nOpen lines for the bishop.",
        "",
        "",
        "",
        "The bishop eyes f7.",
        "",
    ]


def test_a_note_with_an_empty_tip_is_its_text() -> None:
    script = MODULE.replace(
        'text:"Black hits e4 at once."', 'text:"Black hits e4 at once.",tip:""'
    )
    assert written(2, script=script).end().comment == "Black hits e4 at once."


def test_only_the_first_line_opens_with_the_course_s_tagline() -> None:
    assert written(1).comment == "Bishop to c4, eyes on f7."
    assert written(2).comment == ""


def test_text_no_page_shows_is_left_out() -> None:
    course = courses()[0]
    for number in (1, 2):
        text = game_to_pgn(COLLECTION, line_game(course, number))
        assert "No page" not in text and "Nor this" not in text


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('4:{move:"Bc4"', '4:{move:"Nf3"', "line 1 puts its note for Nf3 on Bc4"),
        (
            '4:{move:"Bc4"',
            '9:{move:"Bc4"',
            "line 1 has a note for its half-move 10, past",
        ),
        ("f1c4 f8c5", "f1c4 f8c4", "line 1 plays 'f8c4', illegal in"),
    ],
)
def test_a_line_that_cannot_be_written_as_the_site_has_it_fails(
    old: str, new: str, message: str
) -> None:
    assert MODULE.count(old) == 1, old
    with pytest.raises(FetchError, match=f"Chesstyle course 'italian-game' {message}"):
        written(1, script=MODULE.replace(old, new))


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            'const v=[{id:"italian-game",name:',
            'const v=[{name:"Italian Game",id:"italian-game",title:',
            "exports no values that look like the course list",
        ),
        ('side:"black"', 'side:"both"', "'caro-kann' is played from no side: 'both'"),
        ('5:{move:"Nf6"', 'x:{move:"Nf6"', "line 2 has a note for no move: 'x'"),
        (
            '5:{move:"Nf6",text:"Black hits e4 at once."}',
            '5:"Nf6"',
            "note 5 is not an object",
        ),
        ('text:"Black hits e4 at once."', "text:N", "line 2's note 5 is not a string"),
        (
            ',lines:[{id:"advance"',
            ',lines:[],x:[{id:"advance"',
            "'caro-kann' has no lines",
        ),
    ],
)
def test_a_chunk_in_a_shape_this_does_not_understand_fails(
    old: str, new: str, message: str
) -> None:
    assert MODULE.count(old) == 1, old
    with pytest.raises(ScriptError, match=message):
        courses(MODULE.replace(old, new))


@pytest.mark.parametrize(
    "target",
    [
        f"{ROOT}/learn/openings/course/italian-game",
        "https://www.chesstyle.net/learn/openings/course/italian-game/?mode=learn#top",
        "italian-game",
        " Italian-Game ",
    ],
)
def test_targets(target: str) -> None:
    assert OpeningCoursesExtractor(target).course == "italian-game"


@pytest.mark.parametrize(
    "target",
    [
        "",
        f"{ROOT}/learn/openings",  # a listing of courses, not a course
        f"{ROOT}/learn/openings/course/",
        f"{ROOT}/learn/openings/studio",
        "https://example.com/learn/openings/course/italian-game",
    ],
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(ValueError, match="could not read a Chesstyle opening course"):
        OpeningCoursesExtractor(target)


async def test_a_course_s_url_downloads_each_of_its_lines() -> None:
    fetcher = SiteFetcher(site(STEM, MODULE))
    extractor = OpeningCoursesExtractor(f"{ROOT}/learn/openings/course/italian-game")
    collection, refs = await extractor.discover(fetcher)
    assert collection == COLLECTION
    assert [(ref.id, ref.path) for ref in refs] == [
        ("1", ("01-giuoco-piano",)),
        ("2", ("02-two-knights",)),
    ]
    item = await extractor.fetch(fetcher, refs[1])
    assert (item.headers["Event"], item.comment) == ("Two Knights", "")


async def test_a_course_the_site_does_not_have_is_refused() -> None:
    with pytest.raises(UnknownTarget, match="Chesstyle has no opening course 'dojo'"):
        await OpeningCoursesExtractor("dojo").discover(SiteFetcher(site(STEM, MODULE)))
