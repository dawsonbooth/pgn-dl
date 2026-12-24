"""Endgame Training: a lesson's position, task and idea, and its solution with
comments, sidelines and drawings."""

from __future__ import annotations

import time

import pytest

from pgn_dl.core.extractor import WholeSection
from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.pgn import game_to_pgn
from pgn_dl.sources.chessmind import auth
from pgn_dl.sources.chessmind.endgame_training import EndgameTrainingExtractor

from .conftest import SITE, ApiFetcher

FEN = "8/8/8/4k3/8/8/4P3/4K3 w - - 0 1"

LUCENA = {
    "section": "rook",
    "sort_order": 6,
    "objective": "WIN",
    "fen": FEN,
    "title": "Lucena position",
    "idea": "Build a bridge, as in [King in front](#king-in-front-1#).",
    "intro": "Step up first.",
    "hold_moves": None,
    "start_csl": "Rf4,Gd5",
    "start_cal": "Ye2e4",
    "solution": [
        {"san": "e4", "nag": "!", "comment": "Now the king is cut off", "csl": "Yd4"},
        {
            "san": "Kxe4",
            "variations": [
                [
                    {"san": "Ke6", "comment": "or step back"},
                    {"san": "Ke2", "variations": [[{"san": "Kf2"}]]},
                ]
            ],
        },
        {"san": "Kd2", "cal": "Gd2d4, Rd2e3"},
    ],
    "is_locked": False,
}


@pytest.fixture(autouse=True)
def _signed_in(_visitor: None) -> None:
    auth.save_token("STUB.TOKEN", expires=time.time() + 60)


def served(lesson: dict) -> ApiFetcher:
    """The API, with ``lesson`` at ``lucena``."""
    return ApiFetcher({"endgame-training/lessons/lucena/?lang=en": lesson})


async def written(lesson: dict) -> str:
    """The lesson as the file the extractor writes."""
    extractor, fetcher = EndgameTrainingExtractor("lucena"), served(lesson)
    collection, [ref] = await extractor.discover(fetcher)
    return game_to_pgn(collection, await extractor.fetch(fetcher, ref))


async def test_a_lesson_takes_one_request_and_is_numbered_by_its_place() -> None:
    extractor, fetcher = EndgameTrainingExtractor("lucena"), served(LUCENA)
    collection, [ref] = await extractor.discover(fetcher)
    await extractor.fetch(fetcher, ref)
    assert (collection.slug, ref.path) == ("endgame-training", ("07-lucena",))
    assert len(fetcher.requests) == 1


async def test_a_lesson_is_its_task_its_idea_and_its_solution() -> None:
    headers, _, movetext = (await written(LUCENA)).partition("\n\n")
    assert headers == (
        '[Event "Lucena position"]\n[Site "chessmind.ai"]\n'
        '[Date "????.??.??"]\n[Round "?"]\n'
        '[White "Lucena position"]\n[Black "?"]\n[Result "*"]\n'
        '[ChessmindLessonId "lucena"]\n[ChessmindSection "rook"]\n'
        f'[FEN "{FEN}"]\n[SetUp "1"]'
    )
    assert " ".join(movetext.split()) == (
        "{ Win this position. Key idea: Build a bridge, as in King in front. "
        "Step up first. [%cal Ye2e4] [%csl Rf4,Gd5] } "
        "1. e4 $1 { Now the king is cut off [%csl Yd4] } "
        "1... Kxe4 ( 1... Ke6 { or step back } 2. Ke2 ( 2. Kf2 ) ) "
        "2. Kd2 { [%cal Gd2d4,Rd2e3] } *"
    )


async def test_a_position_to_hold_says_for_how_many_moves() -> None:
    fen = FEN.replace(" w ", " b ")
    solution = [{"san": "Ke4"}]
    pgn = await written(
        LUCENA
        | {"objective": "HOLD", "hold_moves": 15, "fen": fen, "solution": solution}
    )
    assert "{ Hold the draw for 15 moves.\n" in pgn
    assert '[White "?"]\n[Black "Lucena position"]' in pgn


PARTS = ("idea", "intro", "start_csl", "start_cal")


async def test_a_part_the_lesson_leaves_empty_is_left_out() -> None:
    pgn = await written(LUCENA | dict.fromkeys(PARTS, ""))
    assert "\n\n{ Win this position. } 1. e4" in pgn


@pytest.mark.parametrize("part", PARTS)
async def test_a_part_missing_from_the_answer_fails(part: str) -> None:
    with pytest.raises(KeyError, match=part):
        await written({k: v for k, v in LUCENA.items() if k != part})


async def test_a_locked_lesson_is_refused() -> None:
    locked = {k: v for k, v in LUCENA.items() if k not in (*PARTS, "solution")}
    with pytest.raises(FetchError, match="lucena is locked: this account") as exc:
        await written(locked | {"is_locked": True})
    # The runner adds no login hint to a 403, and the message has one already.
    assert exc.value.status == 403


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        ({"solution": []}, "lucena has no solution"),
        ({"objective": "MATE"}, "lucena has an unknown objective 'MATE'"),
        ({"objective": "HOLD"}, "unsupported format string"),  # no number of moves
        ({"solution": [{"san": "e4", "nag": "N"}]}, "cannot be played"),
    ],
)
async def test_a_lesson_in_another_shape_fails(changed: dict, message: str) -> None:
    with pytest.raises((FetchError, TypeError, ValueError), match=message):
        await written(LUCENA | changed)


@pytest.mark.parametrize(
    "drawn",
    [
        {"start_csl": "Bf4"},  # a colour the site does not draw in
        {"start_csl": "Rz9"},
        {"start_csl": "Rf4;Gd5"},
        {"start_cal": "Gd2"},
    ],
)
async def test_an_unreadable_drawing_fails(drawn: dict) -> None:
    with pytest.raises(FetchError, match="drawing"):
        await written(LUCENA | drawn)


async def test_a_visitor_is_told_to_sign_in_without_a_request() -> None:
    auth.credentials_path().unlink()
    fetcher = served(LUCENA)
    with pytest.raises(FetchError, match="run: pgn-dl login chessmind"):
        await EndgameTrainingExtractor("lucena").discover(fetcher)
    assert not fetcher.requests


async def test_the_saved_token_is_sent() -> None:
    fetcher = served(LUCENA)
    await EndgameTrainingExtractor("lucena").discover(fetcher)
    [(_, headers)] = fetcher.requests
    assert headers["Authorization"] == "STUB.TOKEN"


async def test_a_lesson_the_site_does_not_have_is_refused() -> None:
    with pytest.raises(UnknownTarget, match="no endgame lesson 'saavedra'"):
        await EndgameTrainingExtractor("saavedra").discover(served(LUCENA))


def test_the_section_s_own_url_is_refused() -> None:
    with pytest.raises(WholeSection, match="give one endgame lesson's URL"):
        EndgameTrainingExtractor.from_url(f"{SITE}/endgame-training")
