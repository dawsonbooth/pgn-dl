"""The curriculum: lessons read from the module that builds them, and each
written as a file of games, one per step with a board.

The module is a miniature in the live minified format: the chess.js helpers
and the standard position (``@pos``, ``@line``, ``@start``, renamed from one
build to the next), the step and lesson helpers, positions computed as it
loads, two stages' lessons spread into one list, and the older lessons' table.
Positions and text are invented. Nothing is captured.
"""

from __future__ import annotations

import chess.pgn
import pytest

from pgn_dl.core import registry
from pgn_dl.core.extractor import WholeSection
from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.models import Collection
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.chesstyle.curriculum import (
    STEM,
    CurriculumExtractor,
    Lesson,
    Line,
    Step,
    layout,
    lesson_from,
    lesson_pgn,
    read_curriculum,
)

from .conftest import ROOT, SiteFetcher, games, site

MODULE = (
    'import{C as j}from"./chess-vendor-Bk7btmKx.js";const se=1,@start=new j().fen();'
    "function @pos(o,s=@start){const r=new j(s);for(const h of o.split(/\\s+/)"
    ".filter(Boolean))r.move(h);return r.fen()}"
    "function @line(o,s){const r=new j(s);return o.split(/\\s+/).filter(Boolean)"
    '.map(h=>{const c=r.move(h);return c.from+c.to+(c.promotion||"")})}'
    'const e=(o,s,r,h=[])=>({type:"teach",title:o,body:s,fen:r,demonstration:h}),'
    't=(o,s,r,h,c,p,A={})=>({type:"move",title:o,prompt:s,fen:r,'
    "lines:[@line(h,r)],hint:c,explanation:p,...A}),"
    'n=(o,s,r,h,c,p)=>({type:"choice",title:o,prompt:s,options:r,answer:h,'
    "explanation:c,fen:p}),"
    'd=(o,s,r,h,c,p=4)=>({type:"workshop",title:o,prompt:s,fen:r,questions:h,'
    "modelNotes:c,minPlies:p}),"
    "a=(o,s,r,h,c,p,A,ae,ne=12)=>({id:o,stage:s,title:r,skill:h,summary:c,"
    "sources:p,steps:A.map((oe,ie)=>({...oe,id:`${o}-${ie+1}`})),habit:ae,"
    "minutes:ne,version:se}),"
    'he=[{id:"beginner",label:"Complete beginner"},{id:"master",label:"Master"}],'
    # Positions, two of them computed as the module loads.
    'B="6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1",O="e4 e5 Nf3 Nc6 Bb5 a6",'
    'U=@pos(O.split(" ").slice(0,4).join(" ")),H=B.replace(" w "," b "),'
    'S=[a("back-rank","beginner","The back rank","Tactics","Mate on the last rank.",'
    '["seirawan"],[e("Weak back ranks",["A king behind its pawns has no square.",'
    '"Count them."],B,[{moves:"Kf1 f6 Ra8+",note:"The king walks out by f7."},'
    '{moves:"Kf1 h6 Ra8+",note:"Luft on h7."}]),'
    't("Find the mate","White mates in one.",B,"Ra8#","Use the open file.",'
    '"The pawns hold the king in.",{terminal:"checkmate"}),'
    'n("Why mate?","What stops the king?",["Its own pawns","The white king"],0,'
    '"The pawns take its squares.")],"Look at your back rank before every move."),'
    'a("open-game","beginner","The open game","Openings","Open with e4.",[],['
    'e("Before the board",["Read this first."]),'
    'e("The Spanish",["The bishop eyes the knight."],U,'
    '[{moves:"Bb5 a6 Ba4",note:"The main line."}]),'
    'n("Make luft","Black to move: which move makes luft?",["h6","Kf8"],0,'
    '"h6 gives the king a square.",H)],"Develop before you attack.",8)],'
    'X=[a("workshop-race","master","Race notebook","Calculation","Count the race.",'
    '[],[d("The race","Analyse the race.",B,["Who is faster?",'
    '"What does a check change?"],["Count the moves.","A check gains a move."])],'
    '"Count before you run.")],ye={"lesson-spanish-game":"open-game",luft:"back-rank"},'
    "ue=[...S,...X];export{ue as A,se as C,he as a,ye as L};"
)

BACK_RANK = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"
SPANISH = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
BLACK_TO_MOVE = "6k1/5ppp/8/8/8/8/8/R5K1 b - - 0 1"


def curriculum_script(position: str = "i", line: str = "re", start: str = "l") -> str:
    return (
        MODULE.replace("@pos", position).replace("@line", line).replace("@start", start)
    )


def lessons(script: str | None = None) -> list[Lesson]:
    return read_curriculum(curriculum_script() if script is None else script)[0]


def lesson(lesson_id: str, script: str | None = None) -> Lesson:
    [found] = [x for x in lessons(script) if x.id == lesson_id]
    return found


# Reading the lessons.


def test_the_lessons_are_read_in_the_site_s_order() -> None:
    assert [(x.id, x.stage, x.title, x.summary, x.habit) for x in lessons()] == [
        (
            "back-rank",
            "beginner",
            "The back rank",
            "Mate on the last rank.",
            "Look at your back rank before every move.",
        ),
        (
            "open-game",
            "beginner",
            "The open game",
            "Open with e4.",
            "Develop before you attack.",
        ),
        (
            "workshop-race",
            "master",
            "Race notebook",
            "Count the race.",
            "Count before you run.",
        ),
    ]


def test_teach_move_and_choice_steps_are_read_with_their_text_and_lines() -> None:
    assert lesson("back-rank").steps == (
        Step(
            1,
            BACK_RANK,
            (
                "Weak back ranks",
                "A king behind its pawns has no square.",
                "Count them.",
            ),
            (
                Line(("Kf1", "f6", "Ra8+"), "The king walks out by f7."),
                Line(("Kf1", "h6", "Ra8+"), "Luft on h7."),
            ),
        ),
        Step(
            2,
            BACK_RANK,
            ("Find the mate", "White mates in one.", "Hint: Use the open file."),
            # The line helper's moves, as UCI.
            (Line(("a1a8",), "The pawns hold the king in."),),
        ),
        Step(
            3,
            None,
            (
                "Why mate?",
                "What stops the king?",
                "A. Its own pawns\nB. The white king",
                "Answer: A. The pawns take its squares.",
            ),
        ),
    )


def test_a_workshop_lists_its_questions_over_the_coaching_notes() -> None:
    [step] = lesson("workshop-race").steps
    assert step.text == (
        "The race",
        "Analyse the race.",
        "- Who is faster?\n- What does a check change?",
        "Coaching notes",
        "Count the moves.",
        "A check gains a move.",
    )


def test_empty_questions_and_coaching_notes_are_left_out() -> None:
    script = curriculum_script().replace(
        '["Who is faster?","What does a check change?"],'
        '["Count the moves.","A check gains a move."]',
        "[],[]",
    )
    [step] = lesson("workshop-race", script).steps
    assert step.text == ("The race", "Analyse the race.")


def test_positions_computed_as_the_module_loads_are_played_with_python_chess() -> None:
    assert [step.fen for step in lesson("open-game").steps] == [
        None,
        SPANISH,
        BLACK_TO_MOVE,
    ]


@pytest.mark.parametrize(
    ("position", "line", "start"), [("$f", "Ab", "_0"), ("re", "i", "q")]
)
def test_the_chess_helpers_are_found_by_what_they_do_not_by_name(
    position: str, line: str, start: str
) -> None:
    assert lessons(curriculum_script(position, line, start)) == lessons()


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("ue=[...S,...X]", "ue=[S,X]", "exports no values that look like the lesson"),
        (
            "ue=[...S,...X];export{ue as A,",
            "ue=[...S,...X],Z=[...X];export{ue as A,Z as Y,",
            "exports 2 values that look like the lesson list",
        ),
        ('e("Weak back ranks",', "e(`Weak ${se}`,", "step 1's title is not a string"),
        (
            '"Ra8#","Use the open file."',
            '"Ra9#","Use the open file."',
            "plays 'Ra9#', illegal in 6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1",
        ),
        ('type:"choice"', 'type:"quiz"', "step 3 is of an unknown kind: 'quiz'"),
        (",ye as L}", "}", "exports no values that look like the older lessons' table"),
        (
            '"The white king"],0,',
            '"The white king"],2,',
            "'back-rank' step 3's right answer is not one of its answers",
        ),
        (
            '"Count them."],B,[{moves:"Kf1 f6 Ra8+",',
            '"Count them."],B,[{line:"Kf1 f6 Ra8+",',
            "'back-rank' step 1 plays out a line without moves",
        ),
        (
            '"Count them."],B,[{moves:"Kf1 f6 Ra8+",',
            '"Count them."],B,[{moves:" ",',
            "'back-rank' step 1 plays out a line without moves",
        ),
        ("ue=[...S,...X]", "ue=[...S,...X,...se]", "spreads a number in an array"),
    ],
)
def test_a_module_in_a_shape_this_does_not_understand_fails(
    old: str, new: str, message: str
) -> None:
    script = curriculum_script()
    assert script.count(old) == 1, old
    with pytest.raises(ScriptError, match=message):
        lessons(script.replace(old, new))


def test_the_lesson_list_exported_under_two_names_is_one_list() -> None:
    script = curriculum_script().replace("export{ue as A,", "export{ue as A,ue as Z,")
    assert lessons(script) == lessons()


# Writing a lesson.

COLLECTION = Collection("chesstyle", "curriculum", "curriculum", "Curriculum")


def written(lesson_id: str, script: str | None = None) -> list[chess.pgn.Game]:
    """A lesson as the file the extractor writes, read back game by game."""
    return games(lesson_pgn(COLLECTION, lesson(lesson_id, script)))


def test_each_step_with_a_board_is_a_game_named_for_its_lesson() -> None:
    first, second = written("back-rank")
    assert dict(first.headers) == {
        "Event": "The back rank",
        "Site": "chesstyle.net",
        "Date": "????.??.??",
        "Round": "1",
        "White": "The back rank",
        "Black": "?",
        "Result": "*",
        "ChesstyleLessonId": "back-rank",
        "ChesstyleStage": "beginner",
        "FEN": BACK_RANK,
        "SetUp": "1",
    }
    assert second.headers["Round"] == "2"


def test_a_teach_step_s_lines_branch_where_they_depart_each_noted_at_its_end() -> None:
    first, _ = written("back-rank")
    assert first.comment == (
        "Mate on the last rank.\n\nWeak back ranks\n\n"
        "A king behind its pawns has no square.\n\nCount them."
    )
    assert [node.san() for node in first.mainline()] == ["Kf1", "f6", "Ra8+"]
    assert first.end().comment == "The king walks out by f7."
    king_move = first.next()
    assert king_move is not None
    other = king_move.variations[1]
    assert [other.san(), other.end().san()] == ["h6", "Ra8+"]
    assert other.end().comment == "Luft on h7."


def test_a_move_step_gives_its_hint_before_the_move_and_explains_after() -> None:
    _, second = written("back-rank")
    assert (
        second.comment
        == "Find the mate\n\nWhite mates in one.\n\nHint: Use the open file."
    )
    assert [node.san() for node in second.mainline()] == ["Ra8#"]


def test_a_step_without_a_board_follows_the_game_before_and_the_habit_ends_all() -> (
    None
):
    _, second = written("back-rank")
    assert second.end().comment == (
        "The pawns hold the king in.\n\n"
        "Why mate?\n\nWhat stops the king?\n\nA. Its own pawns\nB. The white king\n\n"
        "Answer: A. The pawns take its squares.\n\n"
        "Take into your next game: Look at your back rank before every move."
    )


def test_a_step_without_a_board_follows_the_mainline_not_a_variation() -> None:
    lines = (Line(("Kf1", "f6", "Ra8+"), "Check."), Line(("Kf1", "f6", "Ra7"), "Wait."))
    steps = (Step(1, BACK_RANK, ("Two lines",), lines), Step(2, None, ("After.",)))
    [game] = games(lesson_pgn(COLLECTION, Lesson("x", "beginner", "X", "", "", steps)))
    assert game.end().comment == "Check.\n\nAfter."
    *_, last = game.mainline()
    assert last.parent.variations[1].comment == "Wait."


def test_lines_ending_on_the_same_move_keep_both_notes() -> None:
    lines = (Line(("a1a8",), "One."), Line(("Ra8#",), "Two."))
    steps = (Step(1, BACK_RANK, ("The same move",), lines),)
    [game] = games(lesson_pgn(COLLECTION, Lesson("x", "beginner", "X", "", "", steps)))
    assert [node.san() for node in game.mainline()] == ["Ra8#"]
    assert game.end().comment == "One.\n\nTwo."
    assert len(game.variations) == 1


def test_an_empty_hint_is_left_out() -> None:
    script = curriculum_script().replace('"Use the open file."', '""')
    assert lesson("back-rank", script).steps[1].text == (
        "Find the mate",
        "White mates in one.",
    )


def test_a_step_without_a_board_before_any_game_leads_the_next() -> None:
    first, _ = written("open-game")
    assert (first.headers["Round"], first.headers["FEN"]) == ("2", SPANISH)
    assert first.comment == (
        "Open with e4.\n\nBefore the board\n\nRead this first.\n\n"
        "The Spanish\n\nThe bishop eyes the knight."
    )
    assert [node.san() for node in first.mainline()] == ["Bb5", "a6", "Ba4"]


def test_a_position_with_black_to_move_is_played_from_black_s_side() -> None:
    _, choice = written("open-game")
    assert (choice.headers["White"], choice.headers["Black"]) == ("?", "The open game")
    # With no move to follow, the answer and the habit end the game comment.
    assert choice.next() is None
    assert choice.comment == (
        "Make luft\n\nBlack to move: which move makes luft?\n\nA. h6\nB. Kf8\n\n"
        "Answer: A. h6 gives the king a square.\n\n"
        "Take into your next game: Develop before you attack."
    )


def test_a_line_with_an_illegal_move_fails_the_lesson() -> None:
    script = curriculum_script().replace('"Bb5 a6 Ba4"', '"Bb5 a6 Bc8"')
    with pytest.raises(
        FetchError, match="Chesstyle lesson 'open-game' step 2 plays 'Bc8', illegal in"
    ):
        written("open-game", script)


# Targets and the extractor.


@pytest.mark.parametrize(
    "target",
    [
        f"{ROOT}/learn/lessons?lesson=knight-forks",
        "https://www.chesstyle.net/learn/lessons/?lesson=knight-forks#top",
        f"{ROOT}/learn/lessons?stage=amateur&lesson=knight-forks",
        "knight-forks",
        "  Knight-Forks\n",
    ],
)
def test_targets(target: str) -> None:
    assert lesson_from(target) == "knight-forks"


@pytest.mark.parametrize(
    ("target", "whole"),
    [
        (f"{ROOT}/learn/lessons", "all of the curriculum"),
        (f"{ROOT}/learn/lessons/", "all of the curriculum"),
        (f"{ROOT}/learn/lessons?lesson=", "all of the curriculum"),
        (f"{ROOT}/learn/lessons?stage=amateur", "a stage of the curriculum"),
    ],
)
def test_the_curriculum_s_own_url_is_refused(target: str, whole: str) -> None:
    with pytest.raises(WholeSection, match=f"is {whole}; give one lesson's"):
        lesson_from(target)


def test_the_registry_refuses_the_curriculum_s_own_url() -> None:
    with pytest.raises(WholeSection, match="is all of the curriculum"):
        registry.resolve_url(f"{ROOT}/learn/lessons")


@pytest.mark.parametrize(
    "target",
    [
        "",
        "knight forks",
        f"{ROOT}/learn",
        f"{ROOT}/learn/lessons/knight-forks",
        "https://example.com/learn/lessons?lesson=knight-forks",
    ],
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(
        ValueError, match="could not read a Chesstyle lesson"
    ) as refused:
        lesson_from(target)
    assert not isinstance(refused.value, WholeSection)


def test_each_lesson_is_a_file_in_a_numbered_directory_per_stage() -> None:
    assert [(x.id, path) for x, path in layout(lessons())] == [
        ("back-rank", ("01-beginner", "01-back-rank")),
        ("open-game", ("01-beginner", "02-open-game")),
        ("workshop-race", ("02-master", "01-workshop-race")),
    ]


async def test_a_lesson_s_url_downloads_that_lesson_at_its_place() -> None:
    fetcher = SiteFetcher(site(STEM, curriculum_script()))
    extractor = CurriculumExtractor(f"{ROOT}/learn/lessons?lesson=open-game")
    collection, refs = await extractor.discover(fetcher)
    assert (collection.source, collection.kind) == ("chesstyle", "curriculum")
    assert (collection.slug, collection.name) == ("curriculum", "Curriculum")
    assert [(ref.id, ref.path) for ref in refs] == [
        ("open-game", ("01-beginner", "02-open-game"))
    ]
    asked = len(fetcher.requests)
    item = await extractor.fetch(fetcher, refs[0])
    assert len(fetcher.requests) == asked  # discovery already read every lesson
    assert item.pgn is not None
    assert [game.headers["Round"] for game in games(item.pgn)] == ["2", "3"]


async def test_an_older_lesson_s_id_downloads_the_lesson_it_maps_to() -> None:
    fetcher = SiteFetcher(site(STEM, curriculum_script()))
    extractor = CurriculumExtractor(f"{ROOT}/learn/lessons?lesson=lesson-spanish-game")
    _, refs = await extractor.discover(fetcher)
    assert [(ref.id, ref.path) for ref in refs] == [
        ("open-game", ("01-beginner", "02-open-game"))
    ]


async def test_a_lesson_the_curriculum_does_not_have_is_refused() -> None:
    fetcher = SiteFetcher(site(STEM, curriculum_script()))
    with pytest.raises(
        UnknownTarget, match="Chesstyle's curriculum has no lesson 'knight-forks'"
    ):
        await CurriculumExtractor("knight-forks").discover(fetcher)
