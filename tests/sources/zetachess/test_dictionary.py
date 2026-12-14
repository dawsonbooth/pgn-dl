"""The principles and traps dictionaries: an entry's steps replayed as the app
replays them, into games, variations and comments."""

from __future__ import annotations

import chess
import pytest

from pgn_dl.core.models import Collection, ItemRef
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.bundle import App
from pgn_dl.sources.zetachess.dictionary import (
    PRINCIPLES,
    TRAPS,
    PrinciplesExtractor,
    TrapsExtractor,
    read_dictionary,
)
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

COLLECTION = Collection("zetachess", "principles", "principles", "Principles")

TABLE = {
    "Temel kavramlar": "Basic concepts",
    "Açılış prensipleri": "Opening principles",
    "Nedir?": "What is it?",
    "Neden önemli?": "Why does it matter?",
    "Örnek": "Example",
    "Nasıl yapılır?": "How is it done?",
    "Akılda tut": "Keep in mind",
    "İlk tuzaklar": "First traps",
    "Tuzak": "Trap",
    "Tahtada": "On the board",
    "Nasıl kaçınılır?": "How to avoid it?",
    "Düşmezse ne olur?": "What if they don’t fall for it?",
    "Fikir": "Idea",
    "Güvenli tuzak": "Safe trap",
    "Dikkat: düşmezse biraz geride kalırsın": "Careful: if they don’t fall for it, you’re a little worse",
    "Riskli tuzak: düşmezse açıkça geride kalırsın": "Risky trap: if they don’t fall for it, you’re clearly worse",
    "Maçta denemeden önce": "Before you try it in a game",
    "Peki rakip tuzağı görürse? Burada {fall} yerine {defense} oynarsa tuzak tutmaz. "
    "Şimdi ne yapacağına bakalım.": "But what if your opponent sees the trap? If they play {defense} here instead "
    "of {fall}, the trap fails. Let’s see what you do then.",
    "Erken vezir": "Bringing the queen out early",
    "Vezir erken çıkarsa kovalanır.": "A queen out early gets chased.",
    "Çoban matı": "Scholar's mate",
    "Vezir ve fil f7'ye vurur.": "Queen and bishop hit f7.",
}

PHASES = {
    "nedir": "Nedir?",
    "nasil": "Nasıl yapılır?",
    "neden": "Neden önemli?",
    "ornek": "Örnek",
    "kural": "Akılda tut",
    "dusmezse": "Düşmezse ne olur?",
}
TRAP_PHASES = {
    "nedir": "Tuzak",
    "ornek": "Tahtada",
    "neden": "Neden işe yarıyor?",
    "nasil": "Nasıl kurulur?",
    "kural": "Nasıl kaçınılır?",
    "dusmezse": "Düşmezse ne olur?",
}
ROOK_ENDING = "8/8/8/4k3/8/8/4K3/R7 w - - 0 1"


def after(*moves: str) -> str:
    board = chess.Board()
    for move in moves:
        board.push_san(move)
    return board.fen()


def entry(id: str, term: str, group: str, *steps: dict, **fields: object) -> dict:
    return {
        "id": id,
        "term": term,
        "group": group,
        "summary": "",
        "orientation": "white",
        "steps": list(steps),
        **fields,
    }


def say(phase: str, text: str, **fields: object) -> dict:
    return {"phase": phase, "text": text, **fields}


QUEEN = entry(
    "erken-vezir",
    "Erken vezir",
    "acilis",
    say("nedir", "The queen comes out at once.", squares=["d1"]),
    say("neden", "The opponent gains time."),
    say("ornek", "White takes the centre.", move="e4"),
    say("ornek", "Black too.", move="e5"),
    say("ornek", "The queen comes out.", move="Qh5", arrows=[["d1", "h5", "bad"]]),
    say("ornek", "The knight guards e5.", move="Nc6"),
    say("ornek", "The queen will be chased."),
    say("ornek", "Let's rewind.", fen=after("e4", "e5")),
    say("ornek", "The knight is better.", move="Nf3"),
    say("kural", "Develop your pieces first."),
    summary="Vezir erken çıkarsa kovalanır.",
)
MATERIAL = entry(
    "malzeme",
    "Malzeme",
    "temel",
    say("nedir", "A rook is worth five.", squares=["a1"]),
    start=ROOK_ENDING,
    orientation="black",
)
#: In a group the dictionary does not list, so never shown.
STRAY = entry("eski", "Eski", "eski", say("nedir", "Gone."))

SCHOLAR = entry(
    "coban-mati",
    "Çoban matı",
    "temel",
    say("nedir", "The best-known trap."),
    say("ornek", "The centre.", move="e4"),
    say("ornek", "Black too.", move="e5"),
    say("ornek", "The bishop eyes f7.", move="Bc4", arrows=[["c4", "f7", "bad"]]),
    say("ornek", "The knight develops.", move="Nc6"),
    say("ornek", "The queen joins.", move="Qh5"),
    say("ornek", "A blunder.", move="Nf6"),
    say("ornek", "Mate.", move="Qxf7#"),
    # The steps on avoiding the trap open with the defense: the app drops this.
    say(
        "kural",
        "g6 shuts the queen out.",
        fen=after("e4", "e5", "Bc4", "Nc6", "Qh5"),
        move="g6",
    ),
    say("kural", "Guard f7."),
    summary="Dört hamlede mat.",
    idea="Vezir ve fil f7'ye vurur.",
    ifNotFall={
        "at": 5,
        "defense": "g6",
        "defenseText": "Black chases the queen.",
        "line": ["Qf3", "Nf6"],
        "steps": [
            {"move": "Qf3", "text": "The queen steps back."},
            {"move": "Nf6", "text": "Black develops."},
        ],
        "evalBefore": 0.3,
        "evalAfterDefense": -0.2,
        "evalEnd": -0.1,
        "risk": "medium",
        "advice": "Develop and castle.",
        "checklist": ["Is f7 weak?", "Can the queen be chased?"],
    },
)


def declarations(principles: list[dict], traps: list[dict] | None = None) -> list[str]:
    return [
        "Dl="
        + js(
            [
                {"id": "temel", "name": "Temel kavramlar"},
                {"id": "acilis", "name": "Açılış prensipleri"},
            ]
        ),
        "El=" + js(PHASES),
        "Ol=" + js(principles),
        (
            "uu={items:Ol,groups:Dl,title:`Prensip sözlüğü`,intro:`{seen} / {total}`,"
            "phaseNames:El,seenKey:tu}"
        ),
        "Bc=" + js(traps or [SCHOLAR]),
        "t4={items:Bc,groups:"
        + js([{"id": "temel", "name": "İlk tuzaklar"}])
        + ",title:`Tuzaklar sözlüğü`,phaseNames:"
        + js(TRAP_PHASES)
        + ",seenKey:`zc.traps.seen`,practice:!0}",
    ]


def app(principles: list[dict], traps: list[dict] | None = None) -> App:
    script = entry_script(*declarations(principles, traps), phrases(TABLE))
    return App(script, TABLE)


def written(raw: dict, dictionary=PRINCIPLES) -> list:
    found = app([raw], [raw]) if dictionary is TRAPS else app([raw])
    [item] = read_dictionary(found, dictionary)
    return games(item.pgn(COLLECTION))


def test_entries_are_listed_group_by_group_and_a_stray_one_is_left_out() -> None:
    found = read_dictionary(app([QUEEN, MATERIAL, STRAY]), PRINCIPLES)
    assert [(e.id, e.name, e.group) for e in found] == [
        ("malzeme", "Malzeme", "Basic concepts"),
        ("erken-vezir", "Bringing the queen out early", "Opening principles"),
    ]


def test_an_entry_s_game_names_it_and_its_group() -> None:
    [game] = written(QUEEN)
    assert dict(game.headers) == {
        "Event": "Bringing the queen out early",
        "Site": "zetachess.com",
        "Date": "????.??.??",
        "Round": "1",
        "White": "Bringing the queen out early",
        "Black": "?",
        "Result": "*",
        "ZetaChessPrincipleId": "erken-vezir",
        "ZetaChessGroup": "Opening principles",
    }


def test_the_summary_and_each_phase_s_text_open_the_game() -> None:
    [game] = written(QUEEN)
    assert game.comment == (
        "A queen out early gets chased.\n\nWhat is it?\n\nThe queen comes out at once."
        "\n\nWhy does it matter?\n\nThe opponent gains time.\n\nExample [%csl Gd1]"
    )


def test_a_step_s_move_is_played_with_its_text_and_drawings_after_it() -> None:
    [game] = written(QUEEN)
    e4, _, qh5, nc6 = game.mainline()
    assert e4.comment == "White takes the centre."
    assert qh5.comment == "The queen comes out. [%cal Rd1h5]"
    # Text without a move follows the last move.
    assert nc6.comment == "The knight guards e5.\n\nThe queen will be chased."


def test_a_new_phase_heads_the_move_that_starts_it_after_the_last_move() -> None:
    # PGN has no comment of its own before a move that continues a line.
    setup = entry(
        "kur",
        "Kur",
        "temel",
        say("ornek", "White takes the centre.", move="e4"),
        say("ornek", "Black too.", move="e5"),
        say("nasil", "The knight develops.", move="Nf3"),
    )
    [game] = written(setup)
    _, e5, nf3 = game.mainline()
    assert game.comment == "Example"
    assert e5.comment == "Black too.\n\nHow is it done?"
    assert nf3.comment == "The knight develops."


def test_a_return_to_an_earlier_position_is_a_variation_led_in_by_its_text() -> None:
    [game] = written(QUEEN)
    e5 = game.next().next()
    assert [v.san() for v in e5.variations] == ["Qh5", "Nf3"]
    nf3 = e5.variations[1]
    assert nf3.starting_comment == "Let's rewind."
    # What follows the variation follows its last move, as the app shows it.
    assert (
        nf3.comment
        == "The knight is better.\n\nKeep in mind\n\nDevelop your pieces first."
    )


def test_a_return_that_replays_moves_already_played_starts_a_game_of_its_own() -> None:
    twice = entry(
        "rok",
        "Rok",
        "acilis",
        say("ornek", "First example.", move="e4"),
        say("ornek", "Open game.", move="e5"),
        say("ornek", "Second example.", fen=chess.STARTING_FEN, move="e4"),
        say("ornek", "The Sicilian.", move="c5"),
    )
    first, second = written(twice)
    assert [m.san() for m in first.mainline()] == ["e4", "e5"]
    assert [m.san() for m in second.mainline()] == ["e4", "c5"]
    # Each game opens with its phase.
    assert second.comment == "Example"
    assert second.headers["Round"] == "2"


def test_a_new_position_starts_a_game_of_its_own() -> None:
    ending = entry(
        "kale",
        "Kale",
        "temel",
        say("nedir", "Rooks belong behind pawns.", squares=["e2"]),
        say("ornek", "An ending.", fen=ROOK_ENDING, arrows=[["a1", "a5", "good"]]),
        say("ornek", "Check.", move="Ra5+"),
    )
    first, second = written(ending)
    assert "FEN" not in first.headers
    assert second.headers["FEN"] == ROOK_ENDING
    assert second.comment == "Example\n\nAn ending. [%cal Ga1a5]"
    assert [m.san() for m in second.mainline()] == ["Ra5+"]


def test_text_before_any_board_leads_the_first_game_with_one() -> None:
    ending = entry(
        "kale",
        "Kale",
        "temel",
        say("nedir", "Rooks belong behind pawns."),
        say("ornek", "An ending.", fen=ROOK_ENDING),
        say("ornek", "Check.", move="Ra5+"),
    )
    [game] = written(ending)
    assert game.headers["FEN"] == ROOK_ENDING
    assert (
        game.comment
        == "What is it?\n\nRooks belong behind pawns.\n\nExample\n\nAn ending."
    )


def test_an_entry_starts_where_it_says_seen_from_its_side() -> None:
    [game] = written(MATERIAL)
    assert game.headers["FEN"] == ROOK_ENDING
    assert (game.headers["White"], game.headers["Black"]) == ("?", "Malzeme")


def test_a_trap_s_idea_follows_its_summary() -> None:
    [game] = written(SCHOLAR, TRAPS)
    assert game.headers["ZetaChessTrapId"] == "coban-mati"
    assert game.headers["ZetaChessGroup"] == "First traps"
    assert game.comment == (
        "Dört hamlede mat.\n\nIdea\n\nQueen and bishop hit f7.\n\nTrap\n\nThe best-known trap."
        "\n\nOn the board"
    )


def test_a_trap_branches_where_the_defense_replaces_the_move_that_falls_for_it() -> (
    None
):
    [game] = written(SCHOLAR, TRAPS)
    assert [m.san() for m in game.mainline()] == [
        "e4",
        "e5",
        "Bc4",
        "Nc6",
        "Qh5",
        "Nf6",
        "Qxf7#",
    ]
    qh5 = list(game.mainline())[4]
    _, g6 = qh5.variations
    assert [g6.san(), *(m.san() for m in g6.mainline())] == ["g6", "Qf3", "Nf6"]
    assert g6.starting_comment == (
        "What if they don’t fall for it?\n\n"
        "Careful: if they don’t fall for it, you’re a little worse\n\n"
        "But what if your opponent sees the trap? If they play g6 here instead of Nf6, "
        "the trap fails. Let’s see what you do then."
    )
    assert g6.comment == "Black chases the queen."
    # The advice, then the checklist headed "Before you try it in a game"; the
    # steps on avoiding the trap follow, as in the app.
    assert list(g6.mainline())[-1].comment == (
        "Black develops.\n\nDevelop and castle.\n\nBefore you try it in a game\n"
        "• Is f7 weak?\n• Can the queen be chased?\n\nHow to avoid it?\n\nGuard f7."
    )


def test_a_trap_from_a_position_branches_from_that_position() -> None:
    sicilian = after("e4", "c5")
    trap = entry(
        "kur",
        "Kur",
        "temel",
        say("ornek", "From the Sicilian.", fen=sicilian),
        say("ornek", "The knight.", move="Nf3"),
        say("ornek", "A slip.", move="Nc6"),
        say("ornek", "Then d4.", move="d4"),
        ifNotFall=SCHOLAR["ifNotFall"]
        | {"at": 1, "defense": "d6", "steps": [{"move": "d4", "text": "Open."}]},
    )
    [game] = written(trap, TRAPS)
    assert game.headers["FEN"] == sicilian
    nf3 = game.next()
    assert [v.san() for v in nf3.variations] == ["Nc6", "d6"]
    d6 = nf3.variations[1]
    assert [m.san() for m in d6.mainline()] == ["d4"]


def avoiding(*moves: str) -> dict:
    """The scholar's mate, its steps on avoiding it playing ``moves``."""
    position = after("e4", "e5", "Bc4", "Nc6", "Qh5")
    steps = [
        say("kural", f"{move} defends.", fen=position, move=move) for move in moves
    ]
    return SCHOLAR | {"steps": [*SCHOLAR["steps"][:-2], *steps]}


def test_moving_steps_on_avoiding_a_trap_are_dropped_if_the_first_is_the_defense() -> (
    None
):
    [game] = written(avoiding("g6", "Qe7"), TRAPS)
    qh5 = list(game.mainline())[4]
    assert [v.san() for v in qh5.variations] == ["Nf6", "g6"]


def test_steps_on_avoiding_a_trap_stay_when_a_later_move_is_the_defense() -> None:
    first, _ = written(avoiding("Qe7", "g6"), TRAPS)
    qh5 = list(first.mainline())[4]
    assert [v.san() for v in qh5.variations] == ["Nf6", "g6", "Qe7"]


def test_steps_on_avoiding_a_trap_stay_when_the_first_move_is_not_the_defense() -> None:
    kept = SCHOLAR | {
        "steps": [
            *SCHOLAR["steps"][:-2],
            say(
                "kural",
                "Qe7 guards f7 too.",
                fen=after("e4", "e5", "Bc4", "Nc6", "Qh5"),
                move="Qe7",
            ),
            say("kural", "Guard f7."),
        ]
    }
    [game] = written(kept, TRAPS)
    qh5 = list(game.mainline())[4]
    assert [v.san() for v in qh5.variations] == ["Nf6", "g6", "Qe7"]
    qe7 = qh5.variations[2]
    assert qe7.starting_comment == "How to avoid it?"
    assert qe7.comment == "Qe7 guards f7 too.\n\nGuard f7."


def test_a_return_with_a_move_of_its_own_branches_there() -> None:
    rewind = entry(
        "kur",
        "Kur",
        "temel",
        say("ornek", "White takes the centre.", move="e4"),
        say("ornek", "Black too.", move="e5"),
        say("nasil", "Or the Sicilian.", fen=after("e4"), move="c5"),
    )
    [game] = written(rewind)
    e4 = game.next()
    assert [v.san() for v in e4.variations] == ["e5", "c5"]
    c5 = e4.variations[1]
    assert c5.starting_comment == "How is it done?"
    assert c5.comment == "Or the Sicilian."


def test_an_arrow_s_tone_is_its_colour_and_other_is_yellow() -> None:
    drawn = entry(
        "ok",
        "Ok",
        "temel",
        say("ornek", "Arrows.", move="e4", arrows=[["d1", "h5", "other"]]),
    )
    [game] = written(drawn)
    assert game.next().comment == "Arrows. [%cal Yd1h5]"


def test_a_different_entry_in_another_shape_does_not_stop_this_one() -> None:
    broken = entry("bozuk", "Bozuk", "temel", say("tarih", "Long ago."))
    found = app([broken, QUEEN])
    [bad, good] = read_dictionary(found, PRINCIPLES)
    assert games(good.pgn(COLLECTION))
    with pytest.raises(Unreadable, match="'bozuk' step 1 is of a phase"):
        bad.pgn(COLLECTION)


def test_one_dictionary_s_config_is_read_without_the_other_s() -> None:
    # The traps' entries name nothing in the script; the principles read regardless.
    principles = declarations([QUEEN])
    unreadable = [d.replace("t4={items:Bc,", "t4={items:Xx,") for d in principles]
    found = App(entry_script(*unreadable), TABLE)
    assert [e.id for e in read_dictionary(found, PRINCIPLES)] == ["erken-vezir"]
    with pytest.raises(ScriptError, match="has no traps dictionary's items"):
        read_dictionary(found, TRAPS)


def test_a_dictionary_the_script_lacks_fails() -> None:
    found = App(entry_script("Ol=" + js([QUEEN])), TABLE)
    with pytest.raises(ScriptError, match="has no principles dictionary"):
        read_dictionary(found, PRINCIPLES)


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        (
            entry("x", "X", "temel", say("tarih", "Long ago.")),
            "principle 'x' step 1 is of a phase pgn-dl does not know: 'tarih'",
        ),
        (
            entry("x", "X", "temel", say("ornek", "No.", move="Qh6")),
            "principle 'x' plays 'Qh6', illegal",
        ),
        (
            entry("x", "X", "temel", say("ornek", "Arrow.", arrows=[["d1", "h5"]])),
            "principle 'x' step 1's arrows are not",
        ),
        (
            entry(
                "x", "X", "temel", say("ornek", "Arrow.", arrows=[["d1", "h5", "mor"]])
            ),
            "principle 'x' draws an arrow in a tone pgn-dl does not know: 'mor'",
        ),
        (
            {k: v for k, v in QUEEN.items() if k != "steps"} | {"id": "x"},
            "principle 'x''s steps are missing",
        ),
        (
            entry(
                "x",
                "X",
                "temel",
                say("ornek", "White.", move="e4"),
                say("ornek", "Back.", fen=chess.STARTING_FEN, move="Ke2"),
            ),
            "principle 'x' plays 'Ke2', illegal",
        ),
    ],
)
def test_an_entry_in_another_shape_fails(raw: dict, message: str) -> None:
    with pytest.raises(Unreadable, match=message):
        written(raw)


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ({"risk": "huge"}, "has a risk pgn-dl does not know: 'huge'"),
        ({"steps": None}, "does not fall for it's moves are missing"),
        ({"checklist": None}, "checklist items are missing"),
        ({"advice": None}, "advice is not text"),
    ],
)
def test_a_line_if_they_don_t_fall_for_it_in_another_shape_fails(
    line: dict, message: str
) -> None:
    changed = SCHOLAR | {"ifNotFall": SCHOLAR["ifNotFall"] | line}
    with pytest.raises(Unreadable, match=message):
        written(changed, TRAPS)


def test_a_line_if_they_don_t_fall_for_it_needs_its_phase() -> None:
    phases = [d.replace(",dusmezse:`Düşmezse ne olur?`", "") for d in declarations([])]
    found = App(entry_script(*phases, phrases(TABLE)), TABLE)
    [item] = read_dictionary(found, TRAPS)
    with pytest.raises(Unreadable, match="names no phase 'dusmezse'"):
        item.pgn(COLLECTION)


def test_a_line_if_they_don_t_fall_for_it_past_the_example_fails() -> None:
    late = SCHOLAR | {"ifNotFall": SCHOLAR["ifNotFall"] | {"at": 7}}
    with pytest.raises(
        Unreadable, match="trap 'coban-mati' replaces a move its example"
    ):
        written(late, TRAPS)


@pytest.mark.usefixtures("signed_in")
async def test_an_entry_is_downloaded_into_its_group_s_directory() -> None:
    fetcher = SiteFetcher(site(declarations([QUEEN, MATERIAL, STRAY]), TABLE))
    extractor = PrinciplesExtractor("erken-vezir")
    collection, refs = await extractor.discover(fetcher)
    assert (collection.kind, collection.slug, collection.name) == (
        "principles",
        "principles-dictionary",
        "Principles dictionary",
    )
    assert refs == [
        ItemRef(
            "erken-vezir", ("02-opening-principles", "01-bringing-the-queen-out-early")
        )
    ]
    item = await extractor.fetch(fetcher, refs[0])
    assert {game.headers["ZetaChessPrincipleId"] for game in games(item.pgn)} == {
        "erken-vezir"
    }


@pytest.mark.usefixtures("signed_in")
async def test_a_trap_is_found_by_its_english_name_without_premium() -> None:
    pages = site(declarations([QUEEN]), TABLE) | {f"{ROOT}/api/me": FREE_MEMBER}
    collection, refs = await TrapsExtractor("scholar's mate").discover(
        SiteFetcher(pages)
    )
    assert collection.name == "Traps dictionary"
    assert refs == [ItemRef("coban-mati", ("01-first-traps", "01-scholar-s-mate"))]
