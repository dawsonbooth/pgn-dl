"""The Endgame Course: targets, bands and lessons in order, one file per lesson."""

from __future__ import annotations

import json
from typing import Any

import chess.pgn
import pytest

from pgn_dl.core import registry
from pgn_dl.core.extractor import WholeSection
from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.sources.ignitechess.endgame_course import (
    EndgameCourseExtractor,
    lesson_from,
)

from .conftest import ROOT, SiteFetcher, games, page

COURSE = f"{ROOT}/endgame-course"
LESSON = f"{COURSE}/300-600/two-rooks"

WALL = "7k/8/8/8/8/8/R7/1R4K1 w - - 0 1"
LAST_RANK = "6k1/R7/8/8/8/8/8/1R4K1 b - - 0 1"


def block(kind: str, **data: Any) -> dict[str, Any]:
    return {"id": f"b-{kind}", "type": kind, "sortOrder": 0, "data": data}


def board(*moves: str, fen: str = WALL) -> dict[str, Any]:
    return block(
        "interactive_board", title="The wall", startingFen=fen, moves=list(moves)
    )


def practice(target: str) -> dict[str, Any]:
    return block(
        "practice_position",
        title="Your turn",
        prompt="Use both rooks.",
        fen=WALL,
        target=target,
    )


BLOCKS = (
    block("text_section", title="Overview", body="A common ending.\nLearn it first."),
    block("list_section", title="Key Ideas", items=["Shut a rank.", "Then check."]),
    board("1. Ra7", "{ The seventh is shut. }", "1... Kg8 2. Rb8# { Mate. } *"),
    block("list_section", title="Slips", items=["Checking too soon."]),
    block(
        "static_diagram", title="One rank left", fen=LAST_RANK, body="Black must move."
    ),
    practice("checkmate"),
    block(
        "quiz",
        title="Quiz",
        items=[
            {"question": "Which rank first?", "answer": "The seventh."},
            {"question": "And then?", "answer": "The eighth."},
        ],
    ),
    block("faq", title="FAQ", items=[{"question": "Is it won?", "answer": "Yes."}]),
)


def lesson(slug: str, title: str, *blocks: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": f"lesson-{slug}",
        "slug": slug,
        "title": title,
        "subtitle": f"{title}, step by step.",
        "estimatedRating": "0-300",
        "difficulty": "Beginner",
        "studyTime": "5 minutes",
        "description": f"{title} comes up often.",
        "blocks": list(blocks),
    }


def course_page(*blocks: dict[str, Any]) -> str:
    """A page of the course, with ``blocks`` in the two-rooks lesson."""
    bands = [
        {
            "slug": "0-300",
            "title": "Endings for 0-300",
            "intro": "Mate with the queen.",
            "whoFor": "New players.",
            "skills": ["Boxing the king in"],
            "lessons": [lesson("queen-mate", "Queen Mate")],
        },
        {
            "slug": "300-600",
            "title": "Endings for 300-600",
            "intro": "Win with less.",
            "whoFor": "Improving players.",
            "skills": ["Counting tempi"],
            "lessons": [
                lesson("pawn-race", "Pawn Race"),
                lesson("two-rooks", "Two Rooks", *blocks),
            ],
        },
    ]
    data = json.dumps({"course": {"bands": bands}})
    return page(
        f'<script id="prerender-page-data" type="application/json">{data}</script>'
    )


@pytest.mark.parametrize(
    "target",
    [
        LESSON,
        f"{COURSE}/300-600/Two-Rooks/?ref=blog",
        f"{LESSON}#quiz",
        "https://www.ignitechess.com/el/endgame-course/300-600/two-rooks",
        " two-rooks ",
    ],
)
def test_targets(target: str) -> None:
    assert lesson_from(target) == "two-rooks"


@pytest.mark.parametrize(
    ("target", "whole"),
    [
        (COURSE, "all of the Endgame Course"),
        (f"{COURSE}/0-300", "a band of the Endgame Course"),
    ],
)
def test_the_course_or_a_band_is_refused(target: str, whole: str) -> None:
    with pytest.raises(WholeSection, match=f"is {whole}; give one lesson's URL"):
        lesson_from(target)


def test_the_registry_refuses_a_band_s_url() -> None:
    with pytest.raises(WholeSection, match="is a band"):
        registry.resolve_url(f"{COURSE}/0-300")


@pytest.mark.parametrize(
    "target",
    [
        "",
        f"{LESSON}/edit",
        "https://ignitechess.com/endgame-practice",
        "https://example.com/endgame-course/0-300/two-rooks",
    ],
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(
        ValueError, match="could not read an IgniteChess lesson"
    ) as refused:
        lesson_from(target)
    assert not isinstance(refused.value, WholeSection)


def test_a_lesson_s_url_resolves_to_this_extractor() -> None:
    found = registry.resolve_url(LESSON)
    assert isinstance(found, EndgameCourseExtractor)


@pytest.mark.parametrize(
    ("target", "path"),
    [
        ("two-rooks", ("02-300-600", "02-two-rooks")),
        (f"{COURSE}/300-600/pawn-race", ("02-300-600", "01-pawn-race")),
        ("queen-mate", ("01-0-300", "01-queen-mate")),
    ],
)
async def test_a_lesson_keeps_its_number_in_the_course(
    target: str, path: tuple[str, str]
) -> None:
    fetcher = SiteFetcher({COURSE: course_page()})
    collection, refs = await EndgameCourseExtractor(target).discover(fetcher)
    assert (collection.kind, collection.slug) == ("endgame-course", "endgame-course")
    assert collection.name == "Endgame Course"
    assert [ref.path for ref in refs] == [path]
    assert fetcher.urls == [COURSE]


async def test_a_lesson_the_course_does_not_have_is_refused() -> None:
    with pytest.raises(UnknownTarget, match="Endgame Course has no lesson"):
        await EndgameCourseExtractor("rook-mate").discover(
            SiteFetcher({COURSE: course_page()})
        )


async def test_a_course_page_without_its_data_means_the_site_changed() -> None:
    with pytest.raises(FetchError, match="the site has changed") as refused:
        await EndgameCourseExtractor("two-rooks").discover(
            SiteFetcher({COURSE: page()})
        )
    assert not isinstance(refused.value, UnknownTarget)


async def read_lesson(*blocks: dict[str, Any]) -> list[chess.pgn.Game]:
    fetcher = SiteFetcher({COURSE: course_page(), LESSON: course_page(*blocks)})
    extractor = EndgameCourseExtractor("two-rooks")
    _, [ref] = await extractor.discover(fetcher)
    item = await extractor.fetch(fetcher, ref)
    assert fetcher.urls == [COURSE, LESSON]
    assert item.pgn is not None
    return games(item.pgn)


async def test_each_board_diagram_and_practice_position_is_a_game() -> None:
    found = [game.headers for game in await read_lesson(*BLOCKS)]
    assert [h["FEN"] for h in found] == [WALL, LAST_RANK, WALL]
    assert [h["Round"] for h in found] == ["1", "2", "3"]
    assert [(h["White"], h["Black"]) for h in found] == [
        ("Two Rooks", "?"),
        ("?", "Two Rooks"),
        ("Two Rooks", "?"),
    ]
    for headers in found:
        assert headers["Event"] == "Two Rooks"
        assert headers["Site"] == "ignitechess.com"
        assert headers["IgniteChessSlug"] == "two-rooks"
        assert headers["IgniteChessBand"] == "300-600"


async def test_the_first_game_opens_with_the_band_s_and_the_lesson_s_text() -> None:
    first = (await read_lesson(*BLOCKS))[0]
    assert first.comment.split("\n\n") == [
        "Endings for 300-600",
        "Win with less.",
        "Two Rooks, step by step.",
        "Two Rooks comes up often.",
        "Overview",
        "A common ending.\nLearn it first.",
        "Key Ideas",
        "- Shut a rank.\n- Then check.",
        "The wall",
    ]


async def test_a_list_after_a_board_follows_its_last_move() -> None:
    first = (await read_lesson(*BLOCKS))[0]
    assert [(node.san(), node.comment) for node in first.mainline()] == [
        ("Ra7", "The seventh is shut."),
        ("Kg8", ""),
        ("Rb8#", "Mate.\n\nSlips\n\n- Checking too soon."),
    ]


async def test_a_position_without_moves_has_all_its_text_in_its_comment() -> None:
    _, diagram, position = await read_lesson(*BLOCKS)
    assert diagram.comment == "One rank left\n\nBlack must move."
    assert position.comment.split("\n\n") == [
        "Your turn",
        "Use both rooks.",
        "Play for checkmate.",
        "Quiz",
        "Which rank first?\nThe seventh.",
        "And then?\nThe eighth.",
        "FAQ",
        "Is it won?\nYes.",
    ]


async def test_a_text_section_after_a_game_opens_the_next_one() -> None:
    text = block("text_section", title="Next Idea", body="Cut the king off.")
    tips = block("list_section", title="Tips", items=["Stay far away."])
    first, second = await read_lesson(
        practice("checkmate"), text, tips, board("1. Ra7 *"), text
    )
    assert first.comment.endswith("Play for checkmate.")
    assert second.comment.split("\n\n") == [
        "Next Idea",
        "Cut the king off.",
        "Tips",
        "- Stay far away.",
        "The wall",
    ]
    assert second.end().comment == "Next Idea\n\nCut the king off."


async def test_a_position_to_draw_says_so() -> None:
    [game] = await read_lesson(practice("draw"))
    assert game.comment.endswith("Use both rooks.\n\nHold the draw.")


async def test_a_board_s_opening_comment_follows_its_title() -> None:
    [game] = await read_lesson(
        board("{ Black has two squares. }", "1... Kh8 2. Rb8# *", fen=LAST_RANK)
    )
    assert game.comment.endswith("The wall\n\nBlack has two squares.")


async def test_braces_in_the_text_are_written_as_parentheses() -> None:
    [game] = await read_lesson(
        block("text_section", title="Key Squares", body="Take {a7, b7}."),
        board("1. Ra7 *"),
        block("list_section", title="Slips", items=["Leaving {a7}."]),
    )
    assert "Take (a7, b7)." in game.comment
    assert game.end().comment.endswith("- Leaving (a7).")


@pytest.mark.parametrize(
    ("blocks", "message"),
    [
        ([board("1. Ra7 Kh6 2. Rb6#")], "game 1 has an unreadable move"),
        ([board("1. Ra7 *", fen="7k/8 w")], "game 1 has an unreadable position"),
        (
            [board("1. Ra7 *"), block("video", title="Watch", url="/a.mp4")],
            "kind: 'video'",
        ),
    ],
)
async def test_an_unreadable_lesson_fails(
    blocks: list[dict[str, Any]], message: str
) -> None:
    with pytest.raises(FetchError, match=f"lesson 'two-rooks'.*{message}"):
        await read_lesson(*blocks)
