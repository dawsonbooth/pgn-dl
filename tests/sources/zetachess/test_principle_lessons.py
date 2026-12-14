"""The principle lessons: each principle's prose and board from the API with
its exercises from the script, numbered as the app numbers them."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import UnknownTarget
from pgn_dl.core.models import ItemRef
from pgn_dl.sources.zetachess.principle_lessons import PrincipleLessonsExtractor
from pgn_dl.sources.zetachess.section import PlanRequired
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import ENTRY, FREE_MEMBER, ROOT, SiteFetcher, games, js, site

TABLE = {
    "Rok at.": "Castle.",
    "İki yöne de rok atılabilir.": "You may castle either way.",
}
CASTLES = "4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1"
OPEN_GAME = "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2"
CASTLE = {
    "kind": "move",
    "fen": CASTLES,
    "accept": ["e1g1"],
    "text": "Rok at.",
    "explain": "İki yöne de rok atılabilir.",
}
#: Where the API serves the principles of the member's first account.
PRINCIPLES = "/api/accounts/chesscom/tester/principles"


def principle(id: str, name: str) -> dict:
    board = {
        "fen": OPEN_GAME,
        "orientation": "white",
        "arrows": [],
        "marks": [],
        "caption": "",
    }
    return {
        "id": id,
        "name": name,
        "summary": "",
        "lesson": [],
        "doInstead": [],
        "example": board,
    }


SERVED = [
    principle("merkez", "Take the centre"),
    principle("ekstra", "A principle with no exercises"),
    principle("rok", "Castle early"),
]
#: The app's order of principles, which numbers their lessons. It has one the
#: API does not serve (yeni); the exercises have one neither has (eski).
ORDER = ["rok", "yeni", "merkez", "ekstra"]
EXERCISES = {"merkez": [CASTLE], "rok": [CASTLE], "eski": [CASTLE]}
#: Where the app numbers a principle lesson.
NUMBERED = "cy=e=>({index:Tf.indexOf(e.id),total:Tf.length,series:P(`Prensip`)})"


def fetcher(
    member: dict | None = None, order: list[str] = ORDER, served: list = SERVED
) -> SiteFetcher:
    api = {PRINCIPLES: {"skills": [], "principles": served, "badges": 0}}
    declared = ["Tf=" + js(order), "Ef=" + js(EXERCISES), NUMBERED]
    pages = site(declared, TABLE, api)
    return SiteFetcher(pages | ({f"{ROOT}/api/me": member} if member else {}))


@pytest.mark.usefixtures("signed_in")
async def test_lessons_are_numbered_in_the_app_s_order_of_principles() -> None:
    found = fetcher()
    paths = []
    for target in ["rok", "merkez", "ekstra"]:
        collection, [ref] = await PrincipleLessonsExtractor(target).discover(found)
        paths.append(ref.path)
    assert (collection.kind, collection.slug) == ("principle-lessons", "principles")
    assert paths == [
        ("01-castle-early",),
        ("02-take-the-centre",),
        ("03-a-principle-with-no-exercises",),
    ]


@pytest.mark.usefixtures("signed_in")
async def test_a_principle_the_app_does_not_number_fails_every_lesson() -> None:
    found = fetcher(order=["rok", "merkez"])
    with pytest.raises(Unreadable, match="does not number: ekstra"):
        await PrincipleLessonsExtractor("rok").discover(found)


@pytest.mark.usefixtures("signed_in")
async def test_a_script_that_does_not_number_its_principles_fails() -> None:
    pages = fetcher().pages
    pages[ROOT + ENTRY] = pages[ROOT + ENTRY].replace("total:", "count:")
    with pytest.raises(Unreadable, match="principle lessons"):
        await PrincipleLessonsExtractor("rok").discover(SiteFetcher(pages))


@pytest.mark.usefixtures("signed_in")
async def test_a_principle_without_exercises_is_its_board() -> None:
    found = fetcher()
    extractor = PrincipleLessonsExtractor("ekstra")
    _, refs = await extractor.discover(found)
    [board] = games((await extractor.fetch(found, refs[0])).pgn)
    assert board.headers["FEN"] == OPEN_GAME


@pytest.mark.usefixtures("signed_in")
async def test_a_lesson_is_the_api_s_board_then_the_script_s_exercises() -> None:
    found = fetcher()
    extractor = PrincipleLessonsExtractor("Castle early")
    _, refs = await extractor.discover(found)
    assert refs == [ItemRef("rok", ("01-castle-early",))]
    board, castle = games((await extractor.fetch(found, refs[0])).pgn)
    assert board.headers["FEN"] == OPEN_GAME
    assert castle.comment == "Castle."
    assert castle.headers["ZetaChessLessonId"] == "rok"


@pytest.mark.usefixtures("signed_in")
async def test_exercises_for_a_principle_the_api_does_not_serve_are_left_out() -> None:
    with pytest.raises(UnknownTarget):
        await PrincipleLessonsExtractor("eski").discover(fetcher())


@pytest.mark.usefixtures("signed_in")
async def test_principle_lessons_are_for_premium_members() -> None:
    found = fetcher(FREE_MEMBER)
    with pytest.raises(PlanRequired):
        await PrincipleLessonsExtractor("rok").discover(found)
    assert f"{ROOT}{PRINCIPLES}" not in found.urls
