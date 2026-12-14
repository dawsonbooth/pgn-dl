"""The library's lesson tabs: Start chess by unit, Middlegame and Advanced
tactics as their arrays, Endgame's basic lessons from the script and the API
and its advanced endgames."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import UnknownTarget
from pgn_dl.core.models import ItemRef
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.library import (
    AdvancedTacticsExtractor,
    EndgameExtractor,
    MiddlegameExtractor,
    StartChessExtractor,
)
from pgn_dl.sources.zetachess.section import PlanRequired
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import FREE_MEMBER, ROOT, Raw, SiteFetcher, Status, games, js, site

TABLE = {
    "Tahta ve taşlar": "The board and the pieces",
    "Şah ve mat": "Check and checkmate",
    "Tahta": "The board",
    "At": "The knight",
    "Mat": "Checkmate",
    "İzole vezir piyonu": "The isolated queen's pawn",
    "Ara hamle": "The in-between move",
    "Vancura": "The Vancura position",
    "Bir kare fark": "One square makes the difference",
    "Beyaz oynar ve kazanır.": "White to play and win.",
    "Doğru! {move} kazancı korur.": "Correct! {move} keeps the win.",
    "Şah çekmek ve mat etmek.": "Giving check and checkmating.",
    "{n}. {unit}": "{n}. {unit}",
    "Merkezdeki yalnız piyon.": "The lone pawn in the centre.",
}
#: The library's tabs, as the app lists them.
TABS = Raw(
    "[{id:`baslangic`,name:P(`Satranca başla`)},{id:`acilislar`,name:P(`Açılışlar`)},"
    "...Df.length>0?[{id:`orta-oyun`,name:P(`Orta oyun`)}]:[],"
    "...Fv.length>0?[{id:`ileri-oyun-sonu`,name:P(`Oyun sonu`)}]:[],"
    "...Of.length>0?[{id:`ileri-taktik`,name:P(`İleri taktik`)}]:[]]"
)
KINGS = "8/8/8/8/8/8/8/K6k w - - 0 1"
LUCENA = "1K6/1P1k4/8/8/8/8/r7/2R5 w - - 0 1"


def lesson(id: str, name: str) -> dict:
    return {"id": id, "name": name, "summary": "", "paragraphs": [], "exercises": []}


def api_lesson(id: str, name: str, fen: str) -> dict:
    board = {
        "fen": fen,
        "orientation": "white",
        "arrows": [],
        "marks": [],
        "caption": "",
    }
    return {
        "id": id,
        "name": name,
        "summary": "",
        "paragraphs": [],
        "keyPoints": [],
        "example": board,
    }


ONE_SQUARE = {
    "id": "bir-kare-fark",
    "name": "Bir kare fark",
    "summary": "",
    "intro": "",
    "positions": [
        {
            "id": "A",
            "fen": "8/8/1K1k4/8/8/P7/8/8 w - - 0 1",
            "prompt": "Beyaz oynar ve kazanır.",
            "explain": "",
            "moves": [{"uci": "a3a4", "san": "a4", "wins": True}],
        }
    ],
}
API = {
    "/api/lessons/kare-kurali": api_lesson(
        "kare-kurali", "The rule of the square", KINGS
    ),
    "/api/lessons/lucena": api_lesson(
        "lucena", "Lucena position: building a bridge", LUCENA
    ),
}


def fetcher(
    member: dict | None = None, table: dict[str, str] = TABLE, **values: object
) -> SiteFetcher:
    """The site, with ``values`` replacing the script's values of those names."""
    declared = {
        "bf": [lesson("tahta", "Tahta")],
        "vf": [lesson("at", "At"), lesson("mat", "Mat")],
        "Df": [lesson("izole", "İzole vezir piyonu")],
        "Of": [lesson("ara-hamle", "Ara hamle")],
        "Fv": [lesson("vancura", "Vancura")],
        "yf": [
            {"name": "Tahta ve taşlar", "summary": "", "lessons": ["tahta", "at"]},
            {"name": "Şah ve mat", "summary": "", "lessons": ["mat"]},
        ],
        # Out of the tab's order: the tab shows the pawn endings first.
        "Sy": [
            {"id": "lucena", "topics": ["rookEndgame"]},
            {"id": "kare-kurali", "topics": ["pawnEndgame"]},
            {"id": "bir-kare-fark", "topics": ["pawnEndgame"], "local": "one-square"},
        ],
        "Ya": ONE_SQUARE,
        "j": TABS,
        **values,
    }
    pages = site(
        [f"{name}={js(value)}" for name, value in declared.items()], table, API
    )
    return SiteFetcher(pages | ({f"{ROOT}/api/me": member} if member else {}))


async def downloaded(extractor, fetcher: SiteFetcher):
    collection, refs = await extractor.discover(fetcher)
    item = await extractor.fetch(fetcher, refs[0])
    return collection, refs, games(item.pgn)


@pytest.mark.usefixtures("signed_in")
async def test_a_start_chess_lesson_is_numbered_within_its_unit_for_any_member() -> (
    None
):
    collection, refs, [game] = await downloaded(
        StartChessExtractor("mat"), fetcher(FREE_MEMBER)
    )
    assert (collection.kind, collection.slug) == ("start-chess", "start-chess")
    assert refs == [ItemRef("mat", ("02-check-and-checkmate", "01-checkmate"))]
    assert game.headers["ZetaChessUnit"] == "Check and checkmate"


@pytest.mark.usefixtures("signed_in")
async def test_a_start_chess_lesson_opens_with_its_unit_s_heading_and_summary() -> None:
    units = [
        {"name": "Tahta ve taşlar", "summary": "", "lessons": ["tahta", "at"]},
        {
            "name": "Şah ve mat",
            "summary": "Şah çekmek ve mat etmek.",
            "lessons": ["mat"],
        },
    ]
    _, _, [game] = await downloaded(StartChessExtractor("mat"), fetcher(yf=units))
    assert game.comment == "2. Check and checkmate\n\nGiving check and checkmating."


@pytest.mark.usefixtures("signed_in")
async def test_the_unit_headings_number_every_unit_as_the_app_does() -> None:
    # The app numbers a unit that has no Start chess lesson too; pgn-dl's
    # directories number only the units it has lessons from.
    units = [
        {"name": "Tahta ve taşlar", "summary": "", "lessons": ["izole"]},
        {"name": "Şah ve mat", "summary": "", "lessons": ["mat"]},
    ]
    _, refs, [game] = await downloaded(StartChessExtractor("mat"), fetcher(yf=units))
    assert refs == [ItemRef("mat", ("01-check-and-checkmate", "01-checkmate"))]
    assert game.comment == "2. Check and checkmate"


@pytest.mark.usefixtures("signed_in")
async def test_a_unit_s_summary_that_is_not_text_fails_only_its_lessons() -> None:
    units = [
        {"name": "Tahta ve taşlar", "summary": "", "lessons": ["tahta", "at"]},
        {"name": "Şah ve mat", "summary": None, "lessons": ["mat"]},
    ]
    found = fetcher(yf=units)
    _, _, [game] = await downloaded(StartChessExtractor("at"), found)
    assert game.comment == "1. The board and the pieces"
    extractor = StartChessExtractor("mat")
    _, refs = await extractor.discover(found)
    with pytest.raises(Unreadable, match="unit 'Check and checkmate''s summary is"):
        await extractor.fetch(found, refs[0])


@pytest.mark.usefixtures("signed_in")
async def test_a_unit_heading_the_english_table_lacks_fails() -> None:
    table = {k: v for k, v in TABLE.items() if k != "{n}. {unit}"}
    extractor = StartChessExtractor("mat")
    found = fetcher(table=table)
    _, refs = await extractor.discover(found)
    with pytest.raises(ScriptError, match="no English for '{n}. {unit}'"):
        await extractor.fetch(found, refs[0])


@pytest.mark.usefixtures("signed_in")
async def test_start_chess_leaves_out_a_unit_s_lesson_from_another_tab() -> None:
    # As in the app, a unit's lesson that Start chess does not have is not shown.
    units = [{"name": "Şah ve mat", "summary": "", "lessons": ["izole", "mat"]}]
    found = fetcher(yf=units)
    with pytest.raises(UnknownTarget):
        await StartChessExtractor("izole").discover(found)
    _, refs = await StartChessExtractor("mat").discover(found)
    assert refs == [ItemRef("mat", ("01-check-and-checkmate", "01-checkmate"))]


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize(
    ("extractor", "target", "path"),
    [
        (MiddlegameExtractor, "izole", ("01-the-isolated-queen-s-pawn",)),
        (AdvancedTacticsExtractor, "ara-hamle", ("01-the-in-between-move",)),
    ],
)
async def test_a_tab_s_lessons_are_the_array_the_tab_list_names(
    extractor, target: str, path: tuple[str, ...]
) -> None:
    _, refs, [game] = await downloaded(extractor(target), fetcher())
    assert refs == [ItemRef(target, path)]
    assert game.headers["ZetaChessLessonId"] == target


@pytest.mark.usefixtures("signed_in")
async def test_a_lesson_outside_start_chess_opens_with_its_own_text() -> None:
    izole = lesson("izole", "İzole vezir piyonu")
    izole["summary"] = "Merkezdeki yalnız piyon."
    _, _, [game] = await downloaded(MiddlegameExtractor("izole"), fetcher(Df=[izole]))
    assert game.comment == "The lone pawn in the centre."


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize(
    "extractor", [MiddlegameExtractor, EndgameExtractor, AdvancedTacticsExtractor]
)
async def test_the_other_tabs_are_for_premium_members(extractor) -> None:
    with pytest.raises(PlanRequired):
        await extractor("izole").discover(fetcher(FREE_MEMBER))


@pytest.mark.usefixtures("signed_in")
async def test_a_tab_the_tab_list_does_not_name_fails() -> None:
    with pytest.raises(Unreadable, match="'orta-oyun'"):
        await MiddlegameExtractor("izole").discover(fetcher(j=Raw("[]")))


@pytest.mark.usefixtures("signed_in")
async def test_a_tab_the_tab_list_names_two_arrays_for_fails() -> None:
    tabs = Raw(TABS[:-1] + ",...Bv.length>0?[{id:`orta-oyun`,name:P(`Orta oyun`)}]:[]]")
    with pytest.raises(Unreadable, match="more than one array for the tab 'orta-oyun'"):
        await MiddlegameExtractor("izole").discover(fetcher(j=tabs))


@pytest.mark.usefixtures("signed_in")
async def test_start_chess_needs_the_tab_list_to_name_every_other_tab() -> None:
    # Otherwise the other tabs' lessons would be taken for Start chess's.
    tabs = Raw(
        "[...Df.length>0?[{id:`orta-oyun`,name:P(`Orta oyun`)}]:[],"
        "...Fv.length>0?[{id:`ileri-oyun-sonu`,name:P(`Oyun sonu`)}]:[]]"
    )
    with pytest.raises(Unreadable, match="names no tab 'ileri-taktik'"):
        await StartChessExtractor("mat").discover(fetcher(j=tabs))


@pytest.mark.usefixtures("signed_in")
async def test_two_start_chess_lessons_of_one_id_fail() -> None:
    found = fetcher(bf=[lesson("tahta", "Tahta"), lesson("at", "At")])
    with pytest.raises(Unreadable, match="more than one lesson with the id 'at'"):
        await StartChessExtractor("mat").discover(found)


@pytest.mark.usefixtures("signed_in")
async def test_a_lesson_in_another_shape_fails_alone() -> None:
    broken = {k: v for k, v in lesson("ara", "Ara hamle").items() if k != "exercises"}
    found = fetcher(Df=[broken, lesson("izole", "İzole vezir piyonu")])
    _, refs, [game] = await downloaded(MiddlegameExtractor("izole"), found)
    assert refs == [ItemRef("izole", ("02-the-isolated-queen-s-pawn",))]
    assert game.headers["Event"] == "The isolated queen's pawn"
    extractor = MiddlegameExtractor("ara")
    _, refs = await extractor.discover(found)
    with pytest.raises(Unreadable, match="'ara''s exercises are missing"):
        await extractor.fetch(found, refs[0])


@pytest.mark.usefixtures("signed_in")
async def test_endgame_lists_its_basic_lessons_pawn_endings_first_then_the_advanced() -> (
    None
):
    found = fetcher()
    paths = {}
    for target in ["kare-kurali", "bir-kare-fark", "lucena", "vancura"]:
        _, [ref] = await EndgameExtractor(target).discover(found)
        paths[target] = ref.path
    assert paths == {
        "kare-kurali": ("01-basic-lessons", "01-the-rule-of-the-square"),
        "bir-kare-fark": ("01-basic-lessons", "02-one-square-makes-the-difference"),
        "lucena": ("01-basic-lessons", "03-lucena-position-building-a-bridge"),
        "vancura": ("02-advanced-endgames", "01-the-vancura-position"),
    }


@pytest.mark.usefixtures("signed_in")
async def test_an_endgame_lesson_asked_for_by_id_is_the_only_one_fetched() -> None:
    found = fetcher()
    found.pages[f"{ROOT}/api/lessons/kare-kurali"] = Status(500)
    await EndgameExtractor("vancura").discover(found)
    _, refs = await EndgameExtractor("lucena").discover(found)
    assert refs == [
        ItemRef("lucena", ("01-basic-lessons", "03-lucena-position-building-a-bridge"))
    ]
    assert [url for url in found.urls if "/api/lessons/" in url] == [
        f"{ROOT}/api/lessons/lucena"
    ]


@pytest.mark.usefixtures("signed_in")
async def test_an_advanced_endgame_asked_for_by_name_fetches_no_lesson() -> None:
    found = fetcher()
    found.pages[f"{ROOT}/api/lessons/kare-kurali"] = Status(500)
    _, refs = await EndgameExtractor("the vancura position").discover(found)
    assert [ref.id for ref in refs] == ["vancura"]
    assert [url for url in found.urls if "/api/lessons/" in url] == []


@pytest.mark.usefixtures("signed_in")
async def test_a_basic_lesson_by_name_fetches_every_lesson_the_api_serves() -> None:
    found = fetcher()
    _, refs = await EndgameExtractor("Lucena position: building a bridge").discover(
        found
    )
    assert [ref.id for ref in refs] == ["lucena"]
    assert [url for url in found.urls if "/api/lessons/" in url] == [
        f"{ROOT}/api/lessons/kare-kurali",
        f"{ROOT}/api/lessons/lucena",
    ]


@pytest.mark.usefixtures("signed_in")
async def test_a_name_two_basic_lessons_share_is_refused() -> None:
    found = fetcher()
    found.pages[f"{ROOT}/api/lessons/lucena"] = api_lesson(
        "lucena", "The rule of the square", LUCENA
    )
    with pytest.raises(UnknownTarget, match="more than one lesson"):
        await EndgameExtractor("The rule of the square").discover(found)


@pytest.mark.usefixtures("signed_in")
async def test_a_basic_lesson_the_api_serves_is_named_and_written_from_it() -> None:
    _, _, [game] = await downloaded(EndgameExtractor("lucena"), fetcher())
    assert game.headers["Event"] == "Lucena position: building a bridge"
    assert game.headers["FEN"] == LUCENA
    assert game.headers["ZetaChessGroup"] == "Basic lessons"


@pytest.mark.usefixtures("signed_in")
async def test_the_one_square_lesson_is_read_from_the_script() -> None:
    _, _, [game] = await downloaded(EndgameExtractor("bir-kare-fark"), fetcher())
    assert game.headers["ZetaChessLessonId"] == "bir-kare-fark"
    assert game.headers["ZetaChessGroup"] == "Basic lessons"
    assert game.variations[0].comment == "Correct! a4 keeps the win."


@pytest.mark.usefixtures("signed_in")
async def test_an_advanced_endgame_names_its_group() -> None:
    _, _, [game] = await downloaded(EndgameExtractor("vancura"), fetcher())
    assert game.headers["ZetaChessGroup"] == "Advanced endgames"


@pytest.mark.usefixtures("signed_in")
async def test_a_basic_lesson_of_a_kind_pgn_dl_does_not_know_fails_alone() -> None:
    basics = [{"id": "yeni", "topics": ["pawnEndgame"], "local": "puzzle"}]
    found = fetcher(Sy=basics)
    with pytest.raises(Unreadable, match="'yeni' is of a kind pgn-dl does not know"):
        await EndgameExtractor("yeni").discover(found)
    _, refs = await EndgameExtractor("vancura").discover(found)
    assert [ref.id for ref in refs] == ["vancura"]
