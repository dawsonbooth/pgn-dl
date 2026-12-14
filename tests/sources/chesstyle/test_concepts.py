"""The concept reference: concepts and practice positions read from their
chunk, each concept written as a file of its board and its drill.

The chunk is a miniature in the live minified format: the categories, the
credit helper, practice positions added to by pushes (one in the site's older
shape), the concept helper, concepts in two lists joined by a push, and the
site's own code around them. Positions and text are invented. Nothing is
captured.
"""

from __future__ import annotations

import chess
import chess.pgn
import pytest

from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.models import Collection
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.chesstyle.concepts import (
    STEM,
    Concept,
    ConceptsExtractor,
    Position,
    concept_pgn,
    read_concepts,
)

from .conftest import ROOT, SiteFetcher, games, site

FORK = "8/2q1k3/8/8/8/2N5/8/4K3 w - - 0 1"
HAYS = "r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1"
EXAMPLE = "r1bqkbnr/pppp1ppp/2n5/4N3/4P3/8/PPPP1PPP/RNBQKB1R w KQkq - 0 4"

MODULE = (
    'const g=[{id:"tactics",label:"Tactics",description:"Forcing patterns."}],'
    'o=(t,n)=>({title:"Winning Chess Tactics for Juniors",author:"Lou Hays",'
    "problem:t,chapter:n}),"
    'a=[{id:"practice-fork-1",conceptIds:["knight-fork","double-attack"],'
    f'prompt:"Fork the king and the queen.",fen:"{FORK}",moves:"c3d5 e7e6 d5c7",'
    'explanation:"Nd5+ forks them."}];'
    'a.push({id:"hays-fork-12",conceptIds:["knight-fork"],prompt:"Win the rook.",'
    f'fen:"{HAYS}",moves:"b5c7 e8d7 c7a8",'
    'explanation:"The knight checks and takes.",source:o(12,"Fork")});'
    "const e=t=>({prerequisites:[],relatedConceptIds:[],lessonIds:[],"
    "practicePositionIds:[],exampleMoves:[],...t}),"
    's=[e({id:"knight-fork",slug:"knight-fork",name:"Knight Fork",'
    'shortDescription:"A knight attacks two pieces at once.",'
    'longDescription:"The knight jumps where nothing can block it.",'
    f'category:"tactics",difficulty:1,seoTitle:"Not shown.",exampleFen:"{EXAMPLE}",'
    'commonSigns:["A king and a queen a knight\'s move apart."],'
    'commonMistakes:["Looking only at captures.","Forgetting the reply."],'
    'whyItMatters:"Forks win material."}),'
    'e({id:"pin",slug:"pin",name:"Pin",shortDescription:"A piece cannot move.",'
    'category:"tactics",difficulty:1,exampleFen:"4k3/8/8/8/8/8/8/4K3 w - - 0 1"})],'
    'p=[e({id:"outpost",slug:"outpost",name:"Outpost",'
    'shortDescription:"A square no pawn can attack.",category:"strategy",'
    'difficulty:2,exampleFen:"4k3/8/8/3N4/8/8/8/4K3 b - - 0 1"})];'
    "s.push(...p);"
    'a.push({id:"practice-outpost-1",conceptIds:["outpost"],'
    'fen:"4k3/8/8/8/8/2N5/8/4K3 w - - 0 1",title:"Old shape",'
    'description:"No page shows this.",objective:"Nor this.",moves:["Nd5"],'
    'explanation:"The knight takes the outpost.",successMessage:"Nor this."});'
    "a.forEach(t=>{(t.conceptIds||[]).forEach(n=>{const i=s.find(c=>c.id===n);"
    "i&&(Array.isArray(i.practicePositionIds)||(i.practicePositionIds=[]),"
    "i.practicePositionIds.includes(t.id)||i.practicePositionIds.push(t.id))})});"
    "const u=t=>s.find(n=>n.slug===t),f=t=>a.find(n=>n.id===t);"
    "export{a as L,s as a,g as b,u as g,f};"
)

COLLECTION = Collection(
    "chesstyle", "concepts", "concept-reference", "Concept reference"
)


def read(script: str = MODULE) -> tuple[list[Concept], list[Position]]:
    return read_concepts(script)


def written(slug: str, script: str = MODULE) -> list[chess.pgn.Game]:
    """A concept as the file the extractor writes, read back game by game."""
    concepts, positions = read(script)
    [concept] = [c for c in concepts if c.slug == slug]
    return games(concept_pgn(COLLECTION, concept, positions))


def test_concepts_and_practice_positions_are_read_pushes_and_all() -> None:
    concepts, positions = read()
    assert [c.id for c in concepts] == ["knight-fork", "pin", "outpost"]
    assert [p.concepts for p in positions] == [
        ("knight-fork", "double-attack"),
        ("knight-fork",),
        ("outpost",),
    ]


def test_a_concept_is_read_with_the_text_its_page_shows() -> None:
    concepts, _ = read()
    assert concepts[0] == Concept(
        id="knight-fork",
        slug="knight-fork",
        name="Knight Fork",
        category="tactics",
        summary="A knight attacks two pieces at once.",
        definition="The knight jumps where nothing can block it.",
        importance="Forks win material.",
        signs=("A king and a queen a knight's move apart.",),
        mistakes=("Looking only at captures.", "Forgetting the reply."),
        fen=EXAMPLE,
    )


def test_a_position_is_read_with_its_credit_or_in_the_older_shape() -> None:
    _, (_, hays, old) = read()
    assert hays == Position(
        concepts=("knight-fork",),
        fen=HAYS,
        moves=("b5c7", "e8d7", "c7a8"),
        prompt="Win the rook.",
        idea="The knight checks and takes.",
        source="Source position: Lou Hays, Winning Chess Tactics for Juniors, #12",
    )
    assert (old.moves, old.prompt) == (("Nd5",), "")


def test_the_board_is_the_first_game_with_the_concept_s_text() -> None:
    board, *_ = written("knight-fork")
    assert dict(board.headers) == {
        "Event": "Knight Fork",
        "Site": "chesstyle.net",
        "Date": "????.??.??",
        "Round": "1",
        "White": "Knight Fork",
        "Black": "?",
        "Result": "*",
        "ChesstyleConceptId": "knight-fork",
        "ChesstyleCategory": "tactics",
        "FEN": EXAMPLE,
        "SetUp": "1",
    }
    assert board.comment == (
        "A knight attacks two pieces at once.\n\n"
        "Plain-English Definition\n\nThe knight jumps where nothing can block it.\n\n"
        "Why It Matters\n\nForks win material.\n\n"
        "Common Signs in Games\n\n- A king and a queen a knight's move apart.\n\n"
        "Common Mistakes\n\n- Looking only at captures.\n- Forgetting the reply."
    )
    assert board.next() is None


def test_the_drill_s_positions_follow_in_order_prompt_before_and_idea_after() -> None:
    _, fork, hays = written("knight-fork")
    assert [(g.headers["Round"], g.headers["FEN"]) for g in (fork, hays)] == [
        ("2", FORK),
        ("3", HAYS),
    ]
    assert fork.comment == "Fork the king and the queen."
    assert [node.san() for node in fork.mainline()] == ["Nd5+", "Ke6", "Nxc7+"]
    assert fork.end().comment == "Nd5+ forks them."
    assert hays.end().comment == (
        "The knight checks and takes.\n\n"
        "Source position: Lou Hays, Winning Chess Tactics for Juniors, #12"
    )


def test_a_credit_without_a_problem_number_names_the_book() -> None:
    credit = '{author:"Lou Hays",title:"Winning Chess Tactics for Juniors"}'
    _, (_, hays, _) = read(MODULE.replace('o(12,"Fork")', credit))
    assert hays.source == (
        "Source position: Lou Hays, Winning Chess Tactics for Juniors"
    )


def test_a_concept_whose_page_shows_no_board_is_set_at_the_standard_position() -> None:
    script = MODULE.replace(',exampleFen:"4k3/8/8/8/8/8/8/4K3 w - - 0 1"', "")
    [board] = written("pin", script)
    assert "FEN" not in board.headers
    assert board.board().fen() == chess.STARTING_FEN
    assert board.comment == "A piece cannot move."


def test_a_concept_without_practice_or_sections_is_its_board_and_summary() -> None:
    [board] = written("pin")
    assert board.comment == "A piece cannot move."


def test_a_position_in_the_older_shape_shows_what_the_site_shows() -> None:
    board, old = written("outpost")
    assert (board.headers["White"], board.headers["Black"]) == ("?", "Outpost")
    assert old.comment == ""
    assert [node.san() for node in old.mainline()] == ["Nd5"]
    assert old.end().comment == "The knight takes the outpost."
    assert "No page shows this" not in str(old)


def test_a_practice_move_that_cannot_be_played_fails_the_concept() -> None:
    with pytest.raises(
        FetchError,
        match="Chesstyle concept 'knight-fork' practice position 2 plays 'c7a7', illegal",
    ):
        written("knight-fork", MODULE.replace("b5c7 e8d7 c7a8", "b5c7 e8d7 c7a7"))


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("s.push(...p);", "s.push(p);", "a concept is not an object"),
        (
            'exampleFen:"4k3/8/8/8/8/8/8/4K3 w - - 0 1"',
            "exampleFen:0",
            "concept 'pin''s board is not a string",
        ),
        ('moves:["Nd5"]', "moves:[]", "position 'practice-outpost-1' has no moves"),
        (
            'source:o(12,"Fork")',
            "source:12",
            "'hays-fork-12''s source is not an object",
        ),
        (
            'a=[{id:"practice-fork-1",conceptIds:',
            'a=[{conceptIds:["x"],id:"practice-fork-1",tags:',
            "exports no values that look like the practice positions",
        ),
    ],
)
def test_a_chunk_in_a_shape_this_does_not_understand_fails(
    old: str, new: str, message: str
) -> None:
    assert MODULE.count(old) == 1, old
    with pytest.raises(ScriptError, match=message):
        read(MODULE.replace(old, new))


@pytest.mark.parametrize(
    "target",
    [
        f"{ROOT}/learn/concept/knight-fork",
        "https://www.chesstyle.net/learn/concept/knight-fork/?ref=x#top",
        "knight-fork",
        "Knight-Fork",
    ],
)
def test_targets(target: str) -> None:
    assert ConceptsExtractor(target).slug == "knight-fork"


@pytest.mark.parametrize(
    "target",
    [
        "",
        f"{ROOT}/learn/concept/",
        f"{ROOT}/learn/library",
        f"{ROOT}/learn/review?concept=knight-fork",
        "https://example.com/learn/concept/knight-fork",
    ],
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(ValueError, match="could not read a Chesstyle concept"):
        ConceptsExtractor(target)


async def test_a_concept_s_url_downloads_it_numbered_in_the_whole_reference() -> None:
    fetcher = SiteFetcher(site(STEM, MODULE))
    extractor = ConceptsExtractor(f"{ROOT}/learn/concept/outpost/")
    collection, refs = await extractor.discover(fetcher)
    assert collection == COLLECTION
    assert [(ref.id, ref.path) for ref in refs] == [("outpost", ("03-outpost",))]
    asked = len(fetcher.requests)
    item = await extractor.fetch(fetcher, refs[0])
    assert len(fetcher.requests) == asked
    assert item.pgn is not None
    assert [g.headers["Round"] for g in games(item.pgn)] == ["1", "2"]


async def test_a_concept_the_site_does_not_have_is_refused() -> None:
    with pytest.raises(UnknownTarget, match="Chesstyle has no concept 'fork'"):
        await ConceptsExtractor("fork").discover(SiteFetcher(site(STEM, MODULE)))
