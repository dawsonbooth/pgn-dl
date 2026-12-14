"""Brilliant moves: the topic's card and a master's sacrifice to find, then the
app's note on it and up to eight half-moves of the game after it."""

from __future__ import annotations

import re

import chess
import chess.pgn
import pytest

from pgn_dl.core.fetch import UnknownTarget
from pgn_dl.core.models import Collection, ItemRef
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.brilliant_moves import (
    BrilliantMovesExtractor,
    read_puzzles,
)
from pgn_dl.sources.zetachess.bundle import App
from pgn_dl.sources.zetachess.section import PlanRequired
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import (
    FREE_MEMBER,
    ROOT,
    SiteFetcher,
    entry_script,
    games,
    js,
    phrases,
    site,
)

COLLECTION = Collection(
    "zetachess", "brilliant-moves", "brilliant-moves", "Brilliant moves"
)

TITLE = "Demir – Yıldız (Örnek oyun), Ankara 1931"
TABLE = {
    TITLE: "Demir – Yıldız (A sample game), Ankara 1931",
    "Merkez piyonu verilir.": "The centre pawn is given up.",
    "Ustanın fedasını bul.": "Find the master's sacrifice.",
    "Parlak hamle nedir?": "What is a brilliant move?",
    "Taşını bilerek verdiğin ve karşılığında daha fazlasını aldığın hamledir: "
    "mat, daha değerli bir taş ya da durdurulamayan bir saldırı.": (
        "A piece given for more."
    ),
    "İlk bakışta hata gibi görünür; güzelliği de buradadır.": "It looks wrong.",
    "Buradaki her bulmacanın ilk hamlesi gerçek bir taş fedasıdır: at, fil, kale "
    "ya da vezir.": "Each first move is a sacrifice.",
    '"Taşım gidiyor" diye vazgeçme. Rakip alırsa ne olur, almazsa ne olur; '
    "ikisini de hesapla.": "Work out both replies.",
    "İpucu çoğu zaman rakip şahtadır: önce şahlara, sonra şahın çevresindeki "
    "savunuculara bak.": "Look at the king.",
}
#: The app's code for the line it plays after a sacrifice.
LINE = "Qy=e=>({line:r.slice(e.ply+1,e.ply+1+Zy)}),Zy=8"
MOVES = (
    "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d4 exd4 "
    "cxd4 Bb4+ Bd2 Bxd2+ Nbxd2 d5 exd5 Nxd5 Qb3 Na5"
)


def puzzle(
    title: str = TITLE,
    moves: str = MOVES,
    ply: int = 8,
    note: str = "Merkez piyonu verilir.",
) -> dict[str, object]:
    return {"title": title, "moves": moves, "ply": ply, "note": note}


def app(
    *puzzles: dict[str, object], table: dict[str, str] = TABLE, line: str = LINE
) -> App:
    script = entry_script("Iy=" + js(list(puzzles)), line, phrases(TABLE))
    return App(script, table)


def written(found: App) -> chess.pgn.Game:
    [game] = games(read_puzzles(found)[0].pgn(COLLECTION))
    return game


def test_the_puzzles_are_numbered_in_the_app_s_order_with_english_titles() -> None:
    found = read_puzzles(app(puzzle(), puzzle("Eski", ply=11)))
    assert [(p.id, p.name) for p in found] == [
        ("1", "Demir – Yıldız (A sample game), Ankara 1931"),
        ("2", "Eski"),
    ]


def test_a_puzzle_opens_with_the_topic_s_card_then_the_prompt() -> None:
    assert written(app(puzzle())).comment == (
        "What is a brilliant move?\n\n"
        "A piece given for more. It looks wrong.\n\n"
        "• Each first move is a sacrifice.\n\n"
        "• Work out both replies.\n\n"
        "• Look at the king.\n\n"
        "Find the master's sacrifice."
    )


def test_a_puzzle_is_the_sacrifice_with_its_note_then_eight_half_moves() -> None:
    game = written(app(puzzle()))
    assert game.board().fen() == (
        "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/PP1P1PPP/RNBQK2R w KQkq - 1 5"
    )
    sacrifice, *line = game.mainline()
    assert sacrifice.san() == "d4"
    assert sacrifice.nags == {3}
    assert sacrifice.comment == "The centre pawn is given up."
    assert [m.san() for m in line] == [
        "exd4",
        "cxd4",
        "Bb4+",
        "Bd2",
        "Bxd2+",
        "Nbxd2",
        "d5",
        "exd5",
    ]
    assert not any(m.comment for m in line)


def test_a_puzzle_s_headers_come_from_its_title() -> None:
    game = written(app(puzzle()))
    assert dict(game.headers) == {
        "Event": "Demir – Yıldız (A sample game), Ankara 1931",
        "Site": "zetachess.com",
        "Date": "1931.??.??",
        "Round": "?",
        "White": "Demir",
        "Black": "Yıldız",
        "Result": "*",
        "FEN": "r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2P2N2/PP1P1PPP/RNBQK2R w KQkq - 1 5",
        "SetUp": "1",
        "ZetaChessPuzzle": "1",
    }


def test_a_sacrifice_by_black_is_set_up_with_black_to_move() -> None:
    game = written(app(puzzle(ply=11)))
    assert game.board().turn == chess.BLACK
    assert "6... Bb4+ $3" in str(game)


def test_the_line_is_as_long_as_the_app_cuts_it() -> None:
    game = written(app(puzzle(), line="Qy=e=>({line:r.slice(e.ply+1,e.ply+1+3)})"))
    assert [m.san() for m in game.mainline()] == ["d4", "exd4", "cxd4", "Bb4+"]


def test_the_line_length_is_the_number_declared_under_its_name() -> None:
    # The build reuses names across scopes: only one Zy here is a number.
    line = "Qy=e=>({line:r.slice(e.ply+1,e.ply+1+Zy)}),Zy=3,Ty=e=>{let Zy=e.at(-1)}"
    game = written(app(puzzle(), line=line))
    assert [m.san() for m in game.mainline()] == ["d4", "exd4", "cxd4", "Bb4+"]


@pytest.mark.parametrize(
    "line",
    [
        "Qy=e=>({line:r.slice(e.ply,e.ply+8)})",
        (
            "Qy=e=>({line:r.slice(e.ply+1,e.ply+1+8)}),"
            "Ry=e=>({line:r.slice(e.ply+1,e.ply+1+5)})"
        ),
        "Qy=e=>({line:r.slice(e.ply+1,t.ply+1+Zy)}),Zy=8",
    ],
)
def test_a_script_that_cuts_the_line_otherwise_or_two_ways_fails(line: str) -> None:
    with pytest.raises(ScriptError, match="does not cut the line after a sacrifice"):
        written(app(puzzle(), line=line))


@pytest.mark.parametrize(
    ("length", "error", "message"),
    [("8.5", Unreadable, "not a whole number"), ("8*2", ScriptError, "code follows")],
)
def test_a_line_length_that_is_not_a_whole_number_as_written_fails(
    length: str, error: type[Exception], message: str
) -> None:
    line = f"Qy=e=>({{line:r.slice(e.ply+1,e.ply+1+Zy)}}),Zy={length}"
    with pytest.raises(error, match=message):
        written(app(puzzle(), line=line))


@pytest.mark.parametrize(
    ("table", "line", "message"),
    [
        ({TITLE: TABLE[TITLE]}, LINE, "no English for 'Parlak hamle nedir"),
        (TABLE, "Qy=1", "does not cut the line"),
    ],
)
def test_listing_reads_neither_the_card_nor_the_line(
    table: dict[str, str], line: str, message: str
) -> None:
    [listed] = read_puzzles(app(puzzle(), table=table, line=line))
    assert listed.id == "1"
    with pytest.raises(ScriptError, match=message):
        listed.pgn(COLLECTION)


def test_a_game_that_ends_sooner_ends_the_puzzle_there() -> None:
    game = written(app(puzzle(moves="e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#", ply=4)))
    assert [m.san() for m in game.mainline()] == ["Qh5", "Nf6", "Qxf7#"]


@pytest.mark.parametrize("ply", [20, -1])
def test_a_sacrifice_outside_the_game_fails(ply: int) -> None:
    with pytest.raises(
        Unreadable, match=f"puzzle 1's sacrifice, at ply {ply}, is not one of"
    ):
        written(app(puzzle(ply=ply)))


def test_an_illegal_move_past_the_line_fails_the_puzzle() -> None:
    # The app replays the whole game to set up every puzzle.
    with pytest.raises(Unreadable, match="puzzle 1 plays 'Ke3', illegal"):
        written(app(puzzle(moves=MOVES + " Ke3")))


@pytest.mark.parametrize(("field", "named"), [("moves", "move list"), ("note", "note")])
def test_a_puzzle_without_its_moves_or_note_fails(field: str, named: str) -> None:
    raw = puzzle()
    del raw[field]
    # The first puzzle has the fields the app's array is found by.
    _, broken = read_puzzles(app(puzzle(), raw))
    with pytest.raises(Unreadable, match=f"puzzle 2's {named} is not text"):
        broken.pgn(COLLECTION)


def test_a_different_puzzle_in_another_shape_does_not_stop_this_one() -> None:
    bad, good = read_puzzles(app(puzzle(ply=99), puzzle()))
    assert games(good.pgn(COLLECTION))
    with pytest.raises(Unreadable, match="puzzle 1's sacrifice, at ply 99"):
        bad.pgn(COLLECTION)


@pytest.mark.parametrize("phrase", ["Ustanın fedasını bul.", "Parlak hamle nedir?"])
def test_a_phrase_the_english_table_lacks_fails(phrase: str) -> None:
    table = {k: v for k, v in TABLE.items() if k != phrase}
    with pytest.raises(ScriptError, match=f"no English for '{re.escape(phrase)}'"):
        written(app(puzzle(), table=table))


@pytest.mark.usefixtures("signed_in")
async def test_two_puzzles_from_one_game_are_told_apart_by_number() -> None:
    fetcher = SiteFetcher(site(["Iy=" + js([puzzle(), puzzle(ply=11)]), LINE], TABLE))
    with pytest.raises(UnknownTarget, match="give one of their ids: 1, 2"):
        # A name may be typed with a plain i for its dotless ı.
        await BrilliantMovesExtractor(
            "Demir – Yildiz (A sample game), Ankara 1931"
        ).discover(fetcher)
    _, refs = await BrilliantMovesExtractor("2").discover(fetcher)
    assert refs == [ItemRef("2", ("02-demir-yildiz-a-sample-game-ankara-1931",))]


@pytest.mark.usefixtures("signed_in")
async def test_a_puzzle_is_downloaded_with_ad_free_but_not_without_a_plan() -> None:
    pages = site(["Iy=" + js([puzzle()]), LINE], TABLE)
    fetcher = SiteFetcher(pages | {f"{ROOT}/api/me": FREE_MEMBER | {"adFree": True}})
    extractor = BrilliantMovesExtractor("1")
    collection, refs = await extractor.discover(fetcher)
    assert (collection.slug, collection.name) == ("brilliant-moves", "Brilliant moves")
    item = await extractor.fetch(fetcher, refs[0])
    [game] = games(item.pgn)
    assert game.headers["ZetaChessPuzzle"] == "1"
    with pytest.raises(PlanRequired):
        await BrilliantMovesExtractor("1").discover(
            SiteFetcher(pages | {f"{ROOT}/api/me": FREE_MEMBER})
        )
