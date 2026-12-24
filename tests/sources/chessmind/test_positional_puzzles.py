"""Positional Puzzles: a file per puzzle, each a position, what to find in it,
and the solution with its comments and sidelines."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from pgn_dl.core.fetch import FetchError
from pgn_dl.core.pgn import game_to_pgn
from pgn_dl.core.runner import Options, run
from pgn_dl.sources.chessmind import auth
from pgn_dl.sources.chessmind.positional_puzzles import PositionalPuzzlesExtractor

from .conftest import API, SITE, ApiFetcher, markup, move

URL = f"{SITE}/positional-puzzles"


def puzzle(number: int, internal_id: str, **headers: str) -> dict:
    return {
        "id": number,
        "internal_id": internal_id,
        "headers": {
            "Fen": "4k3/8/8/8/8/8/4P3/4K3 b - - 0 30",
            "Event": "Winter Open",
            "Site": "Testville",
            "Date": "2019.05.12",
            "Round": "2",
            "White": "Player, A.",
            "Black": "Player, B.",
            "Result": "0-1",
            "WhiteElo": "2310",
            "BlackElo": "2405",
            "Comment": markup("Black is in time with:"),
            **headers,
        },
        "pgn": [
            move("30... Ke7!", "and takes the opposition"),
            [
                move("30... Kd7", starting_comment=markup("Too slow is")),
                move("31. Kf2"),
            ],
            move("31. Kf2"),
        ],
    }


def served(*puzzles: dict, limit: int | None = None) -> ApiFetcher:
    """The API, with ``puzzles``, of which the page opens the first ``limit``."""
    answer = {"positional_puzzles": list(puzzles), "puzzle_limit": limit}
    return ApiFetcher({"positional-puzzles/": answer})


async def written(fetcher: ApiFetcher) -> str:
    """The first puzzle as the file the extractor writes."""
    extractor = PositionalPuzzlesExtractor(URL)
    collection, refs = await extractor.discover(fetcher)
    return game_to_pgn(collection, await extractor.fetch(fetcher, refs[0]))


async def test_a_run_writes_every_puzzle_with_one_request_and_the_site_s_numbers(
    tmp_path: Path,
) -> None:
    fetcher = served(puzzle(31, "k3b1"), puzzle(33, "z8wp"), puzzle(100, "2v8o"))
    report = await run(
        PositionalPuzzlesExtractor(URL),
        fetcher,
        Options(out=tmp_path, delay=0),
        echo=lambda _: None,
    )
    assert (report.written, report.failed) == (3, 0)
    folder = tmp_path / "chessmind" / "positional-puzzles" / "positional-puzzles"
    assert sorted(p.name for p in folder.glob("[0-9]*.pgn")) == [
        "031-k3b1.pgn",
        "033-z8wp.pgn",
        "100-2v8o.pgn",
    ]
    assert [url for url, _ in fetcher.requests] == [f"{API}/positional-puzzles/"]


async def test_a_puzzle_has_its_game_s_headers_its_text_and_its_solution() -> None:
    headers, _, movetext = (await written(served(puzzle(31, "k3b1")))).partition("\n\n")
    assert headers == (
        '[Event "Winter Open"]\n[Site "Testville"]\n[Date "2019.05.12"]\n'
        '[Round "2"]\n[White "Player, A."]\n[Black "Player, B."]\n'
        '[Result "0-1"]\n[WhiteElo "2310"]\n[BlackElo "2405"]\n'
        '[ChessmindPuzzleId "k3b1"]\n'
        '[FEN "4k3/8/8/8/8/8/4P3/4K3 b - - 0 30"]\n[SetUp "1"]'
    )
    assert " ".join(movetext.split()) == (
        "{ Black is in time with: } 30... Ke7 $1 { and takes the opposition } "
        "( { Too slow is } 30... Kd7 31. Kf2 ) 31. Kf2 0-1"
    )


async def test_a_puzzle_whose_game_is_unknown_is_named_by_its_number() -> None:
    unknown = dict.fromkeys(("Event", "Site", "White", "Black"), "?")
    game = puzzle(62, "k3b1", **unknown, WhiteElo="??", BlackElo="??")
    pgn = await written(served(game))
    assert '[Event "Positional puzzle 62"]\n[Site "chessmind.ai"]\n' in pgn
    assert "Elo" not in pgn


@pytest.mark.parametrize("known", ["Event", "White", "Black"])
async def test_a_game_known_in_part_keeps_its_event(known: str) -> None:
    game = dict.fromkeys(("Event", "White", "Black"), "?") | {known: "Someone"}
    pgn = await written(served(puzzle(175, "k3b1", **game)))
    assert f'[Event "{game["Event"]}"]' in pgn


async def test_an_id_cannot_name_a_file_outside_the_collection() -> None:
    fetcher = served(puzzle(31, "../../k3b1"))
    _, [ref] = await PositionalPuzzlesExtractor(URL).discover(fetcher)
    assert ref.path == ("031-k3b1",)


async def test_a_puzzle_the_page_keeps_locked_ends_the_run(tmp_path: Path) -> None:
    said: list[str] = []
    report = await run(
        PositionalPuzzlesExtractor(URL),
        served(puzzle(1, "a1"), puzzle(2, "b2"), puzzle(3, "c3"), limit=2),
        Options(out=tmp_path, delay=0),
        echo=said.append,
    )
    assert (report.written, report.failed, report.stopped) == (2, 1, True)
    [refusal] = [text for text in said if "Stopping" in text]
    assert "positional puzzle c3 is locked for visitors" in refusal
    assert "run: pgn-dl login chessmind" in refusal


async def test_the_saved_token_is_sent() -> None:
    auth.save_token("STUB.TOKEN", expires=time.time() + 60)
    fetcher = served(puzzle(1, "a1"))
    await PositionalPuzzlesExtractor(URL).discover(fetcher)
    [(_, headers)] = fetcher.requests
    assert headers["Authorization"] == "STUB.TOKEN"


async def test_an_answer_without_puzzles_fails() -> None:
    with pytest.raises(FetchError, match="no positional puzzles"):
        await written(served())


async def test_a_puzzle_without_moves_fails() -> None:
    with pytest.raises(FetchError, match="puzzle a1 has no moves"):
        await written(served(puzzle(1, "a1") | {"pgn": []}))


@pytest.mark.parametrize("target", [URL, f" {URL}/ ", f"{URL}/2v8oysqf?ref=x"])
def test_the_section_s_url_or_a_puzzle_s_is_accepted(target: str) -> None:
    PositionalPuzzlesExtractor(target)


@pytest.mark.parametrize("target", ["2v8oysqf", f"{SITE}/positional-puzzles-2", SITE])
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(ValueError, match="not the ChessMind Positional Puzzles URL"):
        PositionalPuzzlesExtractor(target)
