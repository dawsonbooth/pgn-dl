"""The library's lesson tabs: Start chess, Middlegame, Endgame, Advanced tactics.

Each tab is a kind, its lessons compiled into the script (see ``lessons.py``)
in arrays. The tab list names the arrays of Middlegame, Endgame and Advanced
tactics, showing each tab only when its array has lessons
(``...Df.length>0?[{id:`orta-oyun`,...}]:[]``). Start chess is units, each
naming its lessons by id, which are in the lesson arrays the tab list does
not name; a unit's lesson those arrays lack is not shown. So the tab list must
name all three tabs, or another tab's lessons would be taken for Start
chess's. Start chess also offers a "Rules recap", five of its lessons'
exercises again, which is left out. So is the line that introduces each tab
(Start chess's also counts the lessons done). A unit's heading and summary,
shown above its lessons, open each of their files.

Endgame has two groups. The basic lessons are listed with their topics, and
the tab shows the pawn endings among them; the rest come up as the lesson of
the day, by topic, and are numbered after them. The one-square lesson is in
the script; the API serves the others (``/api/lessons/<id>``), names and all,
so one is fetched only when the target is its id, or a name. The advanced
endgames are an array like the other tabs'.

Start chess is open to any member, the other tabs to Premium members (the
app gives others one of their lessons a day, which pgn-dl does not take).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from typing import Any, ClassVar

from ...core.models import Collection
from ...javascript import ScriptError
from .bundle import App, shape
from .client import Client, Member
from .lessons import lesson_pgn, read_api_lesson, read_lesson
from .one_square import one_square_pgn, read_one_square
from .section import Item, SectionExtractor, Unnamed
from .values import Unreadable, obj, objects, string, text, texts

#: A lesson array: ``[{id:`dizilis`,name:`...`,summary:`...`,paragraphs:[``.
LESSONS = shape("[{id:@,name:@,summary:@,paragraphs:[")
#: Start chess's units: ``[{name:`Tahta ve taşlar`,summary:`...`,lessons:[...``.
UNITS = shape("[{name:@,summary:@,lessons:[")
#: Endgame's basic lessons: ``[{id:`kare-kurali`,topics:[`pawnEndgame`]},...``.
BASICS = shape("[{id:@,topics:[")
ONE_SQUARE = shape("{id:@,name:@,summary:@,intro:@,positions:[")
#: Where the tab list names a tab's array: ``...Df.length>0?[{id:`orta-oyun```.
_TAB = r"\.\.\.([\w$]+)\.length>0\?\[\{id:`([\w-]+)`"
#: The tabs the tab list names an array for.
TABS = ("orta-oyun", "ileri-oyun-sonu", "ileri-taktik")
#: Endgame's groups.
BASIC, ADVANCED = "Basic lessons", "Advanced endgames"


def _arrays(app: App) -> dict[str, str]:
    """The name of each tab's array, by the tab's id."""
    arrays: dict[str, str] = {}
    for name, tab in re.findall(_TAB, app.script):
        if arrays.setdefault(tab, name) != name:
            raise ScriptError(
                "the ZetaChess library's tab list names more than one array for "
                f"the tab {tab!r}; the site has changed"
            )
    for tab in TABS:
        if tab not in arrays:
            raise ScriptError(
                f"the ZetaChess library's tab list names no tab {tab!r}; "
                "the site has changed"
            )
    return arrays


def _tab(app: App, tab: str, title: str) -> list[dict[str, Any]]:
    """The lessons of the tab ``tab``, as the tab list names them."""
    what = f"{title} lessons"
    found = app.declared(_arrays(app)[tab], LESSONS, what)
    return objects(found, f"the ZetaChess {what}")


def _lesson_file(
    raw: dict[str, Any],
    app: App,
    headers: Mapping[str, str],
    preface: Callable[[], Sequence[str]],
    collection: Collection,
) -> str:
    """A lesson's file, the lesson read as the script has it."""
    lesson = read_lesson(raw, app)
    return lesson_pgn(collection, lesson, headers, preface())


def _item(
    raw: dict[str, Any],
    app: App,
    group: str = "",
    preface: Callable[[], Sequence[str]] = tuple,
    **headers: str,
) -> Item:
    """A lesson in the script, listed by its id and name."""
    lesson_id = text(raw.get("id"), "a ZetaChess lesson's id")
    name = text(raw.get("name"), f"ZetaChess lesson {lesson_id!r}'s name", app.english)
    write = partial(_lesson_file, raw, app, headers, preface)
    return Item(lesson_id, name, write, group)


def _unit_text(
    app: App, unit: dict[str, Any], number: int, name: str
) -> tuple[str, str]:
    """A Start chess unit's heading and summary, shown above its lessons."""
    what = f"Start chess unit {name!r}'s summary"
    return (
        app.phrase("{n}. {unit}", n=str(number), unit=name),
        string(unit.get("summary"), what, app.english),
    )


def _one_square_file(raw: dict[str, Any], app: App, collection: Collection) -> str:
    lesson = read_one_square(raw, app)
    return one_square_pgn(collection, lesson, {"ZetaChessGroup": BASIC})


def _api_lesson_file(lesson_id: str, raw: Any, collection: Collection) -> str:
    lesson = read_api_lesson(lesson_id, raw)
    return lesson_pgn(collection, lesson, {"ZetaChessGroup": BASIC})


async def _basic(app: App, client: Client, lesson_id: str, local: object) -> Item:
    """An Endgame basic lesson, named from the script or the API."""
    what = f"ZetaChess endgame lesson {lesson_id!r}"
    if local == "one-square":
        raw = obj(app.find(ONE_SQUARE, "one-square lesson"), what)
        name = text(raw.get("name"), f"{what}'s name", app.english)
        return Item(lesson_id, name, partial(_one_square_file, raw, app), BASIC)
    if local is not None:
        raise Unreadable(f"{what} is of a kind pgn-dl does not know")
    raw = obj(await client.lesson(lesson_id), what)
    name = text(raw.get("name"), f"{what}'s name")
    return Item(lesson_id, name, partial(_api_lesson_file, lesson_id, raw), BASIC)


class StartChessExtractor(SectionExtractor):
    key = "zetachess:start-chess"
    title = "Start chess"
    noun = "lesson"

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        tabs = set(_arrays(app).values())
        lessons: dict[str, dict[str, Any]] = {}
        for name, array in app.every(LESSONS, "lessons"):
            if name in tabs:
                continue
            for raw in objects(array, "the ZetaChess Start chess lessons"):
                lesson_id = text(raw.get("id"), "a ZetaChess lesson's id")
                if lesson_id in lessons:
                    raise Unreadable(
                        "the ZetaChess Start chess lessons have more than one "
                        f"lesson with the id {lesson_id!r}"
                    )
                lessons[lesson_id] = raw
        listed = []
        units = objects(
            app.find(UNITS, "Start chess units"), "the ZetaChess Start chess units"
        )
        for number, unit in enumerate(units, start=1):
            name = text(unit.get("name"), "a Start chess unit's name", app.english)
            preface = partial(_unit_text, app, unit, number, name)
            for lesson_id in texts(
                unit.get("lessons"), f"Start chess unit {name!r}'s lessons"
            ):
                if lesson_id in lessons:
                    raw = lessons[lesson_id]
                    listed.append(_item(raw, app, name, preface, ZetaChessUnit=name))
        return listed


class _TabExtractor(SectionExtractor):
    """A lesson of a tab with one array."""

    tab: ClassVar[str]
    noun = "lesson"
    plans = ("Premium",)

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        return [_item(raw, app) for raw in _tab(app, self.tab, self.title)]


class MiddlegameExtractor(_TabExtractor):
    key = "zetachess:middlegame"
    title = "Middlegame"
    tab = "orta-oyun"


class AdvancedTacticsExtractor(_TabExtractor):
    key = "zetachess:advanced-tactics"
    title = "Advanced tactics"
    tab = "ileri-taktik"


class EndgameExtractor(SectionExtractor):
    key = "zetachess:endgame"
    title = "Endgame"
    noun = "lesson"
    plans = ("Premium",)

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        basics = []
        for raw in objects(
            app.find(BASICS, "endgame basic lessons"),
            "the ZetaChess endgame basic lessons",
        ):
            lesson_id = text(raw.get("id"), "a ZetaChess endgame basic lesson's id")
            topics = texts(
                raw.get("topics"), f"ZetaChess endgame lesson {lesson_id!r}'s topics"
            )
            basics.append((lesson_id, "pawnEndgame" in topics, raw.get("local")))
        # The tab's pawn endings first, then the rest, each in the script's order.
        basics.sort(key=lambda basic: not basic[1])
        listed: list[Item | Unnamed] = [
            Unnamed(lesson_id, partial(_basic, app, client, lesson_id, local), BASIC)
            for lesson_id, _, local in basics
        ]
        advanced = _tab(app, "ileri-oyun-sonu", "Advanced endgame")
        return listed + [
            _item(raw, app, ADVANCED, ZetaChessGroup=ADVANCED) for raw in advanced
        ]
