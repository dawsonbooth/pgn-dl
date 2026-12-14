"""Lessons: the library's, the API's endgame lessons and the principle lessons,
each written as a file of games, its board first when it has one, then a game
per exercise."""

from __future__ import annotations

import chess
import pytest

from pgn_dl.core.models import Collection
from pgn_dl.sources.zetachess.bundle import App
from pgn_dl.sources.zetachess.lessons import (
    lesson_pgn,
    read_api_lesson,
    read_lesson,
    read_principle_lesson,
)
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import comments, games

COLLECTION = Collection("zetachess", "middlegame", "middlegame", "Middlegame")

TABLE = {
    "Ağır taşlar": "Heavy pieces",
    "Kaleler açık hatları sever.": "Rooks love open files.",
    "Yedinci yatay": "The seventh rank",
    "Rok at.": "Castle.",
    "İki yöne de rok atılabilir.": "You may castle either way.",
    "Piyonu terfi ettir.": "Promote the pawn.",
    "Vezir olur.": "It becomes a queen.",
    "İki hamlede mat et.": "Mate in two.",
    "Merdiven matı.": "The ladder mate.",
    "Vezir nerede durur?": "Where does the queen stand?",
    "Kendi renginde.": "On its own colour.",
    "Kaç kare var?": "How many squares are there?",
    "Altmış dört.": "Sixty-four.",
    "Kaleyle yıldızları topla.": "Collect the stars with the rook.",
}

LADDER = "7k/8/8/8/8/8/R7/1R4K1 w - - 0 1"
CASTLES = "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1"
PAWN = "8/4P1k1/8/8/8/8/8/4K3 w - - 0 1"


APP = App("", TABLE)


def lesson(*exercises: dict, **fields: object) -> dict:
    return {
        "id": "agir-taslar",
        "name": "Ağır taşlar",
        "summary": "Kaleler açık hatları sever.",
        "paragraphs": ["Yedinci yatay"],
        "exercises": list(exercises),
        **fields,
    }


def move(fen: str, *accept: str, text: str, explain: str, **fields: object) -> dict:
    return {
        "kind": "move",
        "fen": fen,
        "accept": list(accept),
        "text": text,
        "explain": explain,
        **fields,
    }


def quiz(
    question: str, options: list[str], answer: int, explain: str, **fields
) -> dict:
    return {
        "kind": "quiz",
        "question": question,
        "options": options,
        "answer": answer,
        "explain": explain,
        **fields,
    }


CASTLE = move(
    CASTLES, "e1g1", "e1c1", text="Rok at.", explain="İki yöne de rok atılabilir."
)
PROMOTE = move(PAWN, "e7e8", text="Piyonu terfi ettir.", explain="Vezir olur.")
SEQUENCE = {
    "kind": "sequence",
    "fen": LADDER,
    "text": "İki hamlede mat et.",
    "explain": "Merdiven matı.",
    "steps": [{"accept": ["a2a7", "b1b7"], "reply": "h8g8"}, {"accept": ["b1b8"]}],
}
QUEEN = quiz(
    "Vezir nerede durur?", ["d1", "e1"], 0, "Kendi renginde.", fen=chess.STARTING_FEN
)
SQUARES = quiz("Kaç kare var?", ["32", "64"], 1, "Altmış dört.")
REACH = {
    "kind": "reach",
    "piece": "R",
    "start": "a1",
    "stars": ["a6"],
    "text": "Kaleyle yıldızları topla.",
}


def written(raw: dict, headers: dict[str, str] | None = None) -> list:
    return games(lesson_pgn(COLLECTION, read_lesson(raw, APP), headers or {}))


def test_a_lesson_is_read_in_english() -> None:
    read = read_lesson(lesson(CASTLE), APP)
    assert (read.id, read.name, read.summary, read.paragraphs) == (
        "agir-taslar",
        "Heavy pieces",
        "Rooks love open files.",
        ("The seventh rank",),
    )
    assert read.exercises[0].text == ("Castle.",)


def test_the_summary_and_paragraphs_open_the_first_exercise_s_game() -> None:
    [game] = written(lesson(CASTLE))
    assert game.comment == "Rooks love open files.\n\nThe seventh rank\n\nCastle."
    assert game.headers["FEN"] == CASTLES
    # The first move it accepts is the mainline, the others variations.
    assert [v.san() for v in game.variations] == ["O-O", "O-O-O"]
    assert game.variations[0].comment == "You may castle either way."
    assert game.variations[1].comment == ""


def test_a_unit_s_heading_and_summary_open_only_the_lesson_s_first_game() -> None:
    read = read_lesson(lesson(CASTLE, PROMOTE), APP)
    first, second = games(lesson_pgn(COLLECTION, read, {}, ("1. Rooks", "Endings.")))
    assert first.comment.startswith("1. Rooks\n\nEndings.\n\nRooks love open files.")
    assert second.comment == "Promote the pawn."


def test_a_game_s_headers_name_the_lesson_and_its_number() -> None:
    first, second = written(lesson(CASTLE, PROMOTE), {"ZetaChessUnit": "Rooks"})
    assert dict(first.headers) == {
        "Event": "Heavy pieces",
        "Site": "zetachess.com",
        "Date": "????.??.??",
        "Round": "1",
        "White": "Heavy pieces",
        "Black": "?",
        "Result": "*",
        "ZetaChessLessonId": "agir-taslar",
        "ZetaChessUnit": "Rooks",
        "FEN": CASTLES,
        "SetUp": "1",
    }
    assert second.headers["Round"] == "2"


def test_a_pawn_reaching_the_last_rank_becomes_a_queen_as_in_the_app() -> None:
    [game] = written(lesson(PROMOTE))
    assert [m.san() for m in game.mainline()] == ["e8=Q"]


def test_an_accepted_promotion_is_to_a_queen_whatever_piece_it_names() -> None:
    # The app compares a move by its squares and always makes a queen.
    [game] = written(lesson(move(PAWN, "e7e8n", text="x", explain="y")))
    assert [m.san() for m in game.mainline()] == ["e8=Q"]


def test_a_reply_promotes_to_the_piece_it_names() -> None:
    underpromotes = {
        "kind": "sequence",
        "fen": "7k/8/8/8/4K3/8/1p6/8 w - - 0 1",
        "text": "x",
        "explain": "y",
        "steps": [{"accept": ["e4d3"], "reply": "b2b1n"}, {"accept": ["d3c2"]}],
    }
    [game] = written(lesson(underpromotes))
    assert [m.san() for m in game.mainline()] == ["Kd3", "b1=N", "Kc2"]


def test_a_move_exercise_without_an_explanation_is_its_prompt_and_moves() -> None:
    unexplained = {k: v for k, v in PROMOTE.items() if k != "explain"}
    [game] = written(lesson(unexplained))
    assert game.comment.endswith("Promote the pawn.")
    assert [m.san() for m in game.mainline()] == ["e8=Q"]
    assert game.end().comment == ""


def test_a_sequence_without_its_explanation_fails() -> None:
    unexplained = {k: v for k, v in SEQUENCE.items() if k != "explain"}
    with pytest.raises(Unreadable, match="exercise 1's explanation is not text"):
        written(lesson(unexplained))


def test_an_accepted_move_not_in_uci_fails() -> None:
    with pytest.raises(Unreadable, match="plays 'e8=Q', which is not a move in UCI"):
        written(lesson(move(PAWN, "e8=Q", text="x", explain="y")))


def test_a_sequence_plays_each_step_and_the_reply() -> None:
    [game] = written(lesson(SEQUENCE))
    assert [m.san() for m in game.mainline()] == ["Ra7", "Kg8", "Rb8#"]
    assert comments(game)[-1] == "The ladder mate."
    # A step's other accepted moves branch off where the step's move is played.
    assert [v.san() for v in game.variations] == ["Ra7", "Rb7"]


def test_a_quiz_lists_its_answers_and_gives_the_right_one() -> None:
    [game] = written(lesson(QUEEN))
    assert game.comment == (
        "Rooks love open files.\n\nThe seventh rank\n\nWhere does the queen stand?"
        "\n\nA. d1\nB. e1\n\nAnswer: A. On its own colour."
    )
    assert "FEN" not in game.headers


def test_a_quiz_without_a_board_follows_the_moves_of_the_game_before() -> None:
    first, _ = written(lesson(CASTLE, SQUARES, PROMOTE))
    assert first.variations[0].comment == (
        "You may castle either way.\n\nHow many squares are there?\n\nA. 32\nB. 64"
        "\n\nAnswer: B. Sixty-four."
    )


def test_a_quiz_without_a_board_before_any_board_leads_the_first_game() -> None:
    [game] = written(lesson(SQUARES, PROMOTE))
    assert game.comment.startswith(
        "Rooks love open files.\n\nThe seventh rank\n\nHow many"
    )
    assert game.comment.endswith("Sixty-four.\n\nPromote the pawn.")


def test_a_piece_movement_game_is_left_out() -> None:
    assert len(written(lesson(REACH, CASTLE))) == 1


def test_a_lesson_with_no_board_is_set_at_the_standard_position() -> None:
    [game] = written(lesson(REACH, SQUARES))
    assert "FEN" not in game.headers
    assert not game.variations
    assert game.comment.startswith("Rooks love open files.\n\nThe seventh rank\n\nHow")


def test_a_lesson_with_no_exercises_is_its_text() -> None:
    [game] = written(lesson())
    assert game.comment == "Rooks love open files.\n\nThe seventh rank"


def test_a_move_that_cannot_be_played_fails_the_lesson() -> None:
    with pytest.raises(Unreadable, match="exercise 1 plays 'a1a8', illegal"):
        written(lesson(move(PAWN, "a1a8", text="x", explain="y")))


@pytest.mark.parametrize(
    ("exercise", "message"),
    [
        ({"kind": "drag", "fen": PAWN}, "exercise 1 is of a kind pgn-dl does not know"),
        (move(PAWN, text="x", explain="y"), "exercise 1 accepts no move"),
        (
            quiz("q", ["a", "b"], 2, "e"),
            "exercise 1's answer is not one of its answers",
        ),
        ({**SEQUENCE, "steps": []}, "exercise 1 has no steps"),
    ],
)
def test_an_exercise_in_another_shape_fails(exercise: dict, message: str) -> None:
    with pytest.raises(Unreadable, match=message):
        read_lesson(lesson(exercise), APP)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (
            {k: v for k, v in lesson(CASTLE).items() if k != "exercises"},
            "lesson 'agir-taslar''s exercises are missing",
        ),
        (
            {k: v for k, v in lesson(CASTLE).items() if k != "paragraphs"},
            "lesson 'agir-taslar''s paragraphs are missing",
        ),
        (
            lesson({k: v for k, v in SEQUENCE.items() if k != "steps"}),
            "exercise 1's steps are missing",
        ),
    ],
)
def test_a_list_every_lesson_has_fails_when_it_is_missing(
    raw: dict, message: str
) -> None:
    # A key the site renames would otherwise write a file without it.
    with pytest.raises(Unreadable, match=message):
        read_lesson(raw, APP)


API_LESSON = {
    "id": "lucena",
    "name": "Lucena position: building a bridge",
    "summary": "The way to promote with a rook.",
    "paragraphs": ["The king hides.", "The rook blocks."],
    "keyPoints": ["Push the king away.", "Build the bridge."],
    "example": {
        "fen": "1K6/1P1k4/8/8/8/8/r7/2R5 w - - 0 1",
        "orientation": "black",
        "arrows": [
            {"from": "c1", "to": "d1", "tone": "good"},
            {"from": "a2", "to": "a8", "tone": "bad"},
            {"from": "b8", "to": "c8", "tone": "hint"},
        ],
        "marks": ["d4"],
        "caption": "The rook comes to d4.",
    },
    "practiceTopicId": "rookEndgame",
}


def test_an_api_lesson_is_its_board_with_its_text_key_points_and_caption() -> None:
    read = read_api_lesson("lucena", API_LESSON)
    [game] = games(lesson_pgn(COLLECTION, read, {}))
    assert game.headers["FEN"] == "1K6/1P1k4/8/8/8/8/r7/2R5 w - - 0 1"
    assert (game.headers["White"], game.headers["Black"]) == (
        "?",
        "Lucena position: building a bridge",
    )
    # The lesson's screen draws a tone other than good or bad as ``other``, in
    # amber; the squares it marks are teal. PGN's drawings have yellow and green.
    assert game.comment == (
        "The way to promote with a rook.\n\nThe king hides.\n\nThe rook blocks."
        "\n\n• Push the king away.\n\n• Build the bridge.\n\nThe rook comes to d4."
        " [%cal Gc1d1,Ra2a8,Yb8c8] [%csl Gd4]"
    )


def test_an_api_lesson_in_another_shape_fails() -> None:
    with pytest.raises(Unreadable, match="ZetaChess lesson 'lucena''s board is not"):
        read_api_lesson("lucena", API_LESSON | {"example": None})


EXAMPLE = {
    "fen": "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
    "orientation": "white",
    "arrows": [{"from": "d1", "to": "h5", "tone": "bad"}],
    "marks": [],
    "caption": "Red: the queen comes out early.",
}
PRINCIPLE = {
    "id": "vezir-erken",
    "name": "Don't bring your queen out early",
    "summary": "The opponent develops by chasing it.",
    "lesson": ["The queen has to run."],
    "doInstead": ["Develop.", "Castle."],
    "example": EXAMPLE,
}


def test_a_principle_lesson_is_its_board_then_the_script_s_exercises() -> None:
    read = read_principle_lesson(PRINCIPLE, [CASTLE, SQUARES], APP)
    board, castle = games(lesson_pgn(COLLECTION, read, {}))
    assert board.comment == (
        "The opponent develops by chasing it.\n\nThe queen has to run.\n\n• Develop."
        "\n\n• Castle.\n\nRed: the queen comes out early. [%cal Rd1h5]"
    )
    assert board.headers["White"] == "Don't bring your queen out early"
    assert castle.comment == "Castle."
    assert castle.variations[0].comment.endswith("Answer: B. Sixty-four.")
    assert castle.headers["ZetaChessLessonId"] == "vezir-erken"


def test_a_principle_lesson_s_arrows_are_good_or_else_bad_as_the_app_draws_them() -> (
    None
):
    example = EXAMPLE | {
        "arrows": [
            {"from": "d1", "to": "h5", "tone": "other"},
            {"from": "g1", "to": "f3", "tone": "good"},
        ]
    }
    read = read_principle_lesson(PRINCIPLE | {"example": example}, [], APP)
    [board] = games(lesson_pgn(COLLECTION, read, {}))
    assert board.comment.endswith("[%cal Rd1h5,Gg1f3]")
