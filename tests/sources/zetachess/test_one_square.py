"""The one-square lesson: a game per position, the winning move as the
mainline and every other choice as a variation, with the app's verdicts."""

from __future__ import annotations

import pytest

from pgn_dl.core.models import Collection
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.bundle import App
from pgn_dl.sources.zetachess.one_square import one_square_pgn, read_one_square
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import entry_script, games, phrases

COLLECTION = Collection("zetachess", "endgame", "endgame", "Endgame")

TABLE = {
    "Bir kare fark": "One square makes the difference",
    "Şah kayınca hamle değişir.": "When the king shifts, the move changes.",
    "Her tahtada bir hamle seç.": "Choose a move on each board.",
    "Beyaz oynar ve kazanır.": "White to play and win.",
    "Piyonu sür.": "Push the pawn.",
    "Şah bir kare kaydı.": "The king shifted one square.",
    "Önce şah gelir.": "The king comes first.",
    "Doğru! {move} kazancı korur.": "Correct! {move} keeps the win.",
    "{move} kazancı kaçırıyor: siyahın yasal hamlesi kalmıyor. Bu pat, yani beraberlik.": "{move} lets the win slip: Black has no legal move left. That is stalemate, so a draw.",
    "{move} kazancı kaçırıyor. Siyah {reply} oynar ve beraberliği kurtarır.": "{move} lets the win slip. Black plays {reply} and saves the draw.",
    "Siyahın kurtaran cevapları: {moves}.": "Black's saving replies: {moves}.",
}
APP = App(entry_script(phrases(TABLE)), TABLE)


def lost(uci: str, san: str, reply: str, reply_san: str, *saves: str) -> dict:
    return {
        "uci": uci,
        "san": san,
        "wins": False,
        "refute": {"uci": reply, "san": reply_san},
        "saves": list(saves),
    }


ROOK_PAWN = {
    "id": "A",
    "family": "a-piyonu",
    "fen": "8/8/1K1k4/8/8/P7/8/8 w - - 0 1",
    "prompt": "Beyaz oynar ve kazanır.",
    "explain": "Piyonu sür.",
    "moves": [
        lost("b6a5", "Ka5", "d6c5", "Kc5", "Kc5", "Kc6"),
        lost("b6b7", "Kb7", "d6c5", "Kc5", "Kc5"),
        {"uci": "a3a4", "san": "a4", "wins": True},
    ],
}
CORNER = {
    "id": "D",
    "family": "b-piyonu",
    "fen": "k7/3K4/1P6/8/8/8/8/8 w - - 0 1",
    "prompt": "Şah bir kare kaydı.",
    "explain": "Önce şah gelir.",
    "moves": [
        {"uci": "d7c6", "san": "Kc6", "wins": True},
        {"uci": "d7c7", "san": "Kc7", "wins": False, "stalemate": True},
        lost("b6b7", "b7+", "a8b7", "Kxb7", "Kxb7"),
    ],
}
#: Asked only of members in an experiment: left out.
ADAPTIVE = {
    "start": ROOK_PAWN,
    "next": {"a3a4": CORNER},
    "fallback": "a3a4",
    "version": "1",
}


def lesson(*positions: dict, **fields: object) -> dict:
    return {
        "id": "bir-kare-fark",
        "name": "Bir kare fark",
        "summary": "Şah kayınca hamle değişir.",
        "intro": "Her tahtada bir hamle seç.",
        "adaptive": ADAPTIVE,
        "positions": list(positions),
        "version": "2",
        **fields,
    }


def written(*positions: dict, headers: dict[str, str] | None = None) -> list:
    read = read_one_square(lesson(*positions), APP)
    return games(one_square_pgn(COLLECTION, read, headers or {}))


def test_the_lesson_is_read_in_english() -> None:
    read = read_one_square(lesson(ROOK_PAWN), APP)
    assert (read.id, read.name) == ("bir-kare-fark", "One square makes the difference")


def test_each_position_is_a_game_and_the_adaptive_ones_are_left_out() -> None:
    first, second = written(
        ROOK_PAWN, CORNER, headers={"ZetaChessGroup": "Basic lessons"}
    )
    assert dict(first.headers) == {
        "Event": "One square makes the difference",
        "Site": "zetachess.com",
        "Date": "????.??.??",
        "Round": "1",
        "White": "One square makes the difference",
        "Black": "?",
        "Result": "*",
        "ZetaChessLessonId": "bir-kare-fark",
        "ZetaChessGroup": "Basic lessons",
        "FEN": "8/8/1K1k4/8/8/P7/8/8 w - - 0 1",
        "SetUp": "1",
    }
    assert second.headers["Round"] == "2"


def test_the_summary_and_intro_open_the_first_game_and_the_prompt_each_game() -> None:
    first, second = written(ROOK_PAWN, CORNER)
    assert first.comment == (
        "When the king shifts, the move changes.\n\nChoose a move on each board."
        "\n\nWhite to play and win."
    )
    assert second.comment == "The king shifted one square."


def test_the_winning_move_is_the_mainline_with_its_verdict_and_the_explanation() -> (
    None
):
    [game] = written(ROOK_PAWN)
    assert [v.san() for v in game.variations] == ["a4", "Ka5", "Kb7"]
    assert game.variations[0].comment == "Correct! a4 keeps the win.\n\nPush the pawn."


def test_a_losing_move_is_followed_by_the_reply_that_saves_black() -> None:
    [game] = written(ROOK_PAWN)
    ka5, kb7 = game.variations[1:]
    assert ka5.comment == "Ka5 lets the win slip. Black plays Kc5 and saves the draw."
    assert [m.san() for m in ka5.mainline()] == ["Kc5"]
    # Every saving reply is named when there is more than one, as in the app.
    assert ka5.variations[0].comment == "Black's saving replies: Kc5, Kc6."
    assert kb7.variations[0].comment == ""


def test_a_move_that_stalemates_says_so_and_has_no_reply() -> None:
    [game] = written(CORNER)
    kc7 = game.variations[1]
    assert kc7.comment == (
        "Kc7 lets the win slip: Black has no legal move left. That is stalemate, so a draw."
    )
    assert not kc7.variations


def test_of_two_winning_moves_the_first_is_the_mainline() -> None:
    ka6 = {"uci": "b6a6", "san": "Ka6", "wins": True}
    both = ROOK_PAWN | {"moves": [*ROOK_PAWN["moves"][:2], ka6, ROOK_PAWN["moves"][2]]}
    [game] = written(both)
    assert [v.san() for v in game.variations] == ["Ka6", "Ka5", "Kb7", "a4"]
    assert game.variations[3].comment == "Correct! a4 keeps the win."


@pytest.mark.parametrize(
    ("position", "message"),
    [
        (
            ROOK_PAWN | {"moves": ROOK_PAWN["moves"][:2]},
            "position 1 has no winning move",
        ),
        (
            ROOK_PAWN
            | {
                "moves": [
                    {"uci": "b6a5", "san": "Ka5", "wins": False},
                    ROOK_PAWN["moves"][2],
                ]
            },
            "position 1's Ka5 names no reply",
        ),
        (
            ROOK_PAWN | {"moves": [{"uci": "a1a8", "san": "Ra8", "wins": True}]},
            "position 1 plays 'a1a8', illegal",
        ),
        (
            {k: v for k, v in ROOK_PAWN.items() if k != "moves"},
            "position 1's moves are missing",
        ),
        (
            {k: v for k, v in ROOK_PAWN.items() if k != "explain"},
            "position 1's explanation is not text",
        ),
    ],
)
def test_a_position_in_another_shape_fails(position: dict, message: str) -> None:
    with pytest.raises(Unreadable, match=message):
        written(position)


def test_a_lesson_without_its_positions_fails() -> None:
    renamed = {k: v for k, v in lesson(ROOK_PAWN).items() if k != "positions"}
    with pytest.raises(Unreadable, match="'bir-kare-fark''s positions are missing"):
        read_one_square(renamed, APP)


def test_a_verdict_the_app_has_reworded_fails() -> None:
    reworded = {k: v for k, v in TABLE.items() if not k.startswith("Doğru!")}
    with pytest.raises(
        ScriptError, match="has no English for 'Doğru! {move} kazancı korur.'"
    ):
        read_one_square(lesson(ROOK_PAWN), App(APP.script, reworded))
