"""The principle lessons: the Skills tab's principles and their exercises.

The Skills tab shows a principle (castle early, take the centre, ...) as prose
and a board from the API, which serves them with an account's progress (see
``client.py``). The daily session teaches it as a lesson of the same prose and
exercises compiled into the script under the principle's id, with no board. A
lesson is one file, as ``lessons.py`` writes it: the board and the prose, then
the exercises, if any. Lessons are numbered in the app's order of principles
("Principle 3 / 17"), skipping any the API does not serve; it serves them all,
so the numbers are the app's. If the API serves one outside that order, every
run of this kind fails. Exercises for a principle the API does not serve are
never shown, and are left out. Premium members only, like the Skills tab.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import partial
from typing import Any

from ...core.models import Collection
from ...javascript import ScriptError
from .bundle import STRING, App, shape
from .client import Client, Member
from .lessons import lesson_pgn, read_principle_lesson
from .section import Item, SectionExtractor, Unnamed
from .values import Unreadable, obj, text, texts

#: The exercises by principle: ``{merkez:[{kind:`move`,...``.
EXERCISES = r"\{(?:" + STRING + r"|[\w$]+):\[\{kind:"
#: Where the app numbers a principle lesson by the order of principles, which
#: it names: ``index:Tf.indexOf(e.id),total:Tf.length,series:P(`Prensip`)``.
_NUMBERED = r"total:([\w$]+)\.length,series:[\w$]+\(([`\"'])Prensip\2\)"
ORDER = shape("[@")


def _order(app: App) -> tuple[str, ...]:
    """The principles in the order the app numbers their lessons."""
    names = {name for name, _ in re.findall(_NUMBERED, app.script)}
    if len(names) != 1:
        raise ScriptError(
            "the ZetaChess script does not number its principle lessons as pgn-dl "
            "reads it; the site has changed"
        )
    found = app.declared(names.pop(), ORDER, "order of principles")
    return texts(found, "the ZetaChess principles in order")


def _lesson_file(raw: dict[str, Any], app: App, collection: Collection) -> str:
    """A principle lesson's file, with the exercises the script has for it."""
    exercises = obj(
        app.find(EXERCISES, "principle exercises"),
        "the ZetaChess principle exercises",
    )
    lesson = read_principle_lesson(raw, exercises.get(raw.get("id"), []), app)
    return lesson_pgn(collection, lesson, {})


class PrincipleLessonsExtractor(SectionExtractor):
    key = "zetachess:principle-lessons"
    title = "Principles"
    noun = "lesson"
    plans = ("Premium",)

    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        order = _order(app)
        served = {
            text(raw.get("id"), "a ZetaChess principle lesson's id"): raw
            for raw in await client.principles(member)
        }
        if unnumbered := [i for i in served if i not in order]:
            raise Unreadable(
                "the ZetaChess API serves principle lessons the app does not "
                f"number: {', '.join(unnumbered)}"
            )
        listed = []
        for principle_id in order:
            if principle_id in served:
                raw = served[principle_id]
                what = f"ZetaChess principle lesson {principle_id!r}'s name"
                name = text(raw.get("name"), what)
                listed.append(Item(principle_id, name, partial(_lesson_file, raw, app)))
        return listed
