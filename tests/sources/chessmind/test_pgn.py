"""The site's text, read in English, and its move lists, read as a tree."""

from __future__ import annotations

import pytest

from pgn_dl.core.models import Collection, GameItem, MoveNode
from pgn_dl.core.pgn import game_to_pgn
from pgn_dl.sources.chessmind.pgn import read_moves, text

from .conftest import markup, move


@pytest.mark.parametrize(
    ("raw", "english"),
    [
        (markup("A pawn in the middle"), "A pawn in the middle"),
        # One course comment has words outside its languages' tags.
        ("<EN>We castle</EN> <ES>Enrocamos</ES> Black waits", "We castle Black waits"),
        ("Lucena position", "Lucena position"),
        # One course has a Spanish group inside the English one.
        ("<EN>We castle <ES>Enrocamos</ES></EN> <ES>Enrocamos</ES>", "We castle"),
        ('<div class = "comment"></div>', ""),
        (None, ""),
        ('<div class = "comment">[#] <EN>Find the plan:</EN></div>', "Find the plan:"),
        ('<div class = "comment"><EN>A new idea</EN> #NEW_FEN#</div>', "A new idea"),
        (markup("The [Maroczy] bind"), "The [Maroczy] bind"),
        ("As in [Opposition I](#opposition-1#), step aside", "As in Opposition I, step aside"),
        ("[%csl Rd5] [%cal Gb3d5] #SOLVED# <EN>Hits d5</EN> <ES>Ataca</ES>", "[%csl Rd5] [%cal Gb3d5] Hits d5"),
    ],
)  # fmt: skip
def test_text_is_the_english_of_what_the_site_wrote(
    raw: str | None, english: str
) -> None:
    assert text(raw) == english


#: Every language the site writes in but English.
OTHERS = "CA DE ES FR ID IT KO NL PL PT RU TR VI ZH"


def test_the_site_s_other_languages_are_left_out() -> None:
    said = " ".join(f"<{code}>Aroku</{code}>" for code in OTHERS.split())
    assert text(f"<EN>Castle</EN> {said}") == "Castle"


def test_text_in_a_language_not_known_here_is_kept() -> None:
    assert text("<EN>Castle</EN> <EO>Aroku</EO>") == "Castle Aroku"


def written(moves: list) -> str:
    """The movetext of ``moves`` as the file has it, on one line."""
    root = MoveNode(san=None)
    read_moves(moves, root)
    pgn = game_to_pgn(Collection("chessmind", "k", "s", "n"), GameItem(root=root))
    return " ".join(pgn.partition("\n\n")[2].split())


def test_moves_are_read_with_their_glyphs_and_comments() -> None:
    assert written(
        [
            move("1. e4", "A pawn in the middle"),
            move("1... c5!?"),
            move("2. Nf3"),
            move(" Nc6-+", "and Black wins"),
        ]
    ) == (
        "1. e4 { A pawn in the middle } 1... c5 $5 "
        "2. Nf3 Nc6 $19 { and Black wins } *"
    )  # fmt: skip


def test_a_list_among_the_moves_is_played_instead_of_the_move_before_it() -> None:
    assert written(
        [
            move("1. e4"),
            move("1... e5"),
            move("2. Nf3"),
            [
                move("2. f4", starting_comment=markup("Or gambit a pawn:")),
                move(" exf4"),
                [move("2... d5")],
                move("3. Nf3"),
            ],
            [move("2. Nc3", "is quieter")],
            move("2... Nc6"),
        ]
    ) == (
        "1. e4 e5 2. Nf3 ( { Or gambit a pawn: } 2. f4 exf4 ( 2... d5 ) 3. Nf3 ) "
        "( 2. Nc3 { is quieter } ) 2... Nc6 *"
    )


def test_a_list_before_any_move_fails() -> None:
    with pytest.raises(ValueError, match="no move before it"):
        written([[move("1. d4")], move("1. e4")])


@pytest.mark.parametrize("printed", ["1. e5", "1. e4N"])
def test_a_move_that_cannot_be_played_as_printed_fails(printed: str) -> None:
    # The second is a glyph pgn-dl does not know, left on the move.
    with pytest.raises(ValueError, match="cannot be played"):
        written([move(printed)])
