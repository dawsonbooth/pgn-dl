"""Opening courses: a file per line, with the coach's comments and the plans
of the pawn structures the line reaches."""

from __future__ import annotations

import time
from pathlib import Path

import chess
import pytest

from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.pgn import game_to_pgn
from pgn_dl.core.runner import Options, run
from pgn_dl.sources.chessmind import auth
from pgn_dl.sources.chessmind.opening_courses import OpeningCoursesExtractor

from .conftest import SITE, ApiFetcher, markup, move

ISOLATED = {
    "code": "ISOLANI_WHITE",
    "name": "Isolated Pawn",
    "white_plans": ["Break with d4-d5", "Attack the king"],
    "black_plans": ["Block the d5-square"],
}


def played(printed: str, comment: str | None = None, structure=None) -> dict:
    return move(printed, comment, pawn_structure=structure)


E4 = played("1. e4", "A pawn in the middle")


def line(tag: str | None, *moves: dict, fen: str = chess.STARTING_FEN, said="") -> dict:
    pgn_json = {"pgn": list(moves), "headers": {"Fen": fen, "Comment": said}}
    return {"tag": tag, "is_locked": False, "pgn_json": pgn_json}


def locked(tag: str | None) -> dict:
    return {"tag": tag, "is_locked": True, "pgn_json": {"pgn": []}}


def course(*lines: dict, color: str = "w", asked: str = "italian-game") -> ApiFetcher:
    """The API, with a course of ``lines`` at the slug ``asked``."""
    book = {
        "title": "<EN>Italian Game</EN> <ES>Apertura Italiana</ES>",
        "url": "italian-game",
        "interest_color": color,
        "pgn_games": list(lines),
    }
    return ApiFetcher({f"simple_books/{asked}/": {"book": book}})


async def written(fetcher: ApiFetcher, number: int = 1) -> str:
    """Line ``number`` of the course as the file the extractor writes."""
    extractor = OpeningCoursesExtractor("italian-game")
    collection, refs = await extractor.discover(fetcher)
    return game_to_pgn(collection, await extractor.fetch(fetcher, refs[number - 1]))


async def test_a_course_is_a_file_per_line_named_for_its_tag() -> None:
    fetcher = course(*(line(tag, E4) for tag in ("blunder", "main", None)))
    collection, refs = await OpeningCoursesExtractor("italian-game").discover(fetcher)
    assert (collection.slug, collection.name) == ("italian-game", "Italian Game")
    assert [ref.path for ref in refs] == [
        ("01-blunder-line",),
        ("02-main-line",),
        ("03-line",),
    ]


async def test_a_course_asked_for_by_its_other_name_is_filed_under_its_slug() -> None:
    # The app links to a course by either name.
    extractor = OpeningCoursesExtractor(f"{SITE}/openings/the_italian/learn")
    collection, _ = await extractor.discover(
        course(line("main", E4), asked="the_italian")
    )
    assert collection.slug == "italian-game"
    assert collection.headers["ChessmindCourseId"] == "italian-game"


async def test_headers_name_the_line_and_the_course_on_the_side_it_teaches() -> None:
    assert (await written(course(line("blunder", E4)))).startswith(
        '[Event "Line 1: blunder line"]\n[Site "chessmind.ai"]\n'
        '[Date "????.??.??"]\n[Round "?"]\n'
        '[White "Italian Game"]\n[Black "?"]\n[Result "*"]\n'
        '[ChessmindCourse "Italian Game"]\n[ChessmindCourseId "italian-game"]\n\n'
    )
    untagged = await written(course(line(None, E4), color="b"))
    assert '[Event "Line 1"]' in untagged
    assert '[White "?"]\n[Black "Italian Game"]' in untagged


async def test_each_comment_follows_its_move() -> None:
    pgn = await written(
        course(line("main", E4, played("1... e5"), played("2. Nf3!", "Hits e5")))
    )
    assert pgn.endswith(
        "1. e4 { A pawn in the middle } 1... e5 2. Nf3 $1 { Hits e5 } *"
    )


async def test_a_pawn_structure_s_plans_follow_the_first_move_that_reaches_it() -> None:
    pgn = await written(
        course(
            line(
                "main",
                played("1. e4"),
                played("1... c5", "Fighting for d4", ISOLATED),
                played("2. Nf3", None, ISOLATED),
            )
        )
    )
    assert " ".join(pgn.partition("\n\n")[2].split()) == (
        "1. e4 c5 { Fighting for d4 Pawn structure: Isolated Pawn "
        "White plans: - Break with d4-d5 - Attack the king "
        "Black plans: - Block the d5-square } 2. Nf3 *"
    )


async def test_structures_of_one_name_are_told_apart() -> None:
    other = ISOLATED | {"code": "ISOLANI_BLACK", "white_plans": ["Win the pawn"]}
    pgn = await written(
        course(
            line(
                "main", played("1. e4", None, ISOLATED), played("1... e5", None, other)
            )
        )
    )
    assert "- Break with d4-d5" in pgn and "- Win the pawn" in pgn


async def test_a_line_from_another_position_keeps_its_fen_and_opening_comment() -> None:
    fen = "4k3/8/8/8/8/8/4P3/4K3 w - - 0 1"
    said = line("main", played("1. e4"), fen=fen, said=markup("A pawn up"))
    pgn = await written(course(said))
    assert f'[FEN "{fen}"]' in pgn
    assert pgn.endswith("{ A pawn up } 1. e4 *")


async def test_a_course_without_lines_fails() -> None:
    with pytest.raises(FetchError, match="course italian-game has no lines"):
        await OpeningCoursesExtractor("italian-game").discover(course())


async def test_an_open_line_without_moves_fails() -> None:
    with pytest.raises(FetchError, match="course italian-game line 1 has no moves"):
        await written(course(line("main")))


@pytest.mark.parametrize(
    ("signed_in", "reason"),
    [
        (False, "locked for visitors"),
        (True, "its session has expired"),
    ],
)
async def test_a_locked_line_ends_the_run_after_the_open_ones(
    tmp_path: Path, signed_in: bool, reason: str
) -> None:
    if signed_in:
        auth.save_token("STUB.TOKEN", expires=time.time() + 60)
    out, said = tmp_path / "out", []
    report = await run(
        OpeningCoursesExtractor("italian-game"),
        course(line("blunder", E4), locked("main"), locked("main")),
        Options(out=out, delay=0),
        echo=said.append,
    )
    assert (report.written, report.failed, report.stopped) == (1, 1, True)
    kept = out / "chessmind" / "opening-courses" / "italian-game"
    assert (kept / "01-blunder-line.pgn").exists()
    [refusal] = [text for text in said if "Stopping" in text]
    assert "course italian-game line 2" in refusal and reason in refusal
    assert "run: pgn-dl login chessmind" in refusal


async def test_a_url_with_no_course_is_refused() -> None:
    # The site's opening reference pages share /openings/, and are not courses.
    extractor = OpeningCoursesExtractor(f"{SITE}/openings/alekhine-defense")
    with pytest.raises(UnknownTarget, match="no opening course 'alekhine-defense'"):
        await extractor.discover(course(line("main", E4)))
