"""ZetaChess's app: its script, and the English it shows.

ZetaChess is one React app served from one shell page, the sign-in page
``/giris``, which names one entry script. Most of the curated material is
compiled into that script as literals, in Turkish: the lessons, the
dictionaries, the narrated games. The app translates each string as it shows
it, looking the Turkish up whole in a table the entry loads from a chunk of
its own (``"./locales/en.json":()=>_(()=>import(`./en-<hash>.js`),[])``); a
string the table lacks is shown as written, less a trailing ``[context]``.
All three files, the shell, the script and the table, are public, so no
session is sent for them.

The script is minified, and the names it gives values change with every build
and are reused across scopes (one short name is a React internal in one place
and the traps in another). So a value is found by its shape: a pattern for
the start of its literal, as the build writes it, after ``name=``. A value
that names another, such as a spread (``[...,...Tl]``), is resolved the same
way: the value declared under that name with the shape expected. Values are
read with ``javascript.py`` and handed on as plain data, objects as dicts.
When more than one value could be the one looked for, reading fails rather
than picking one.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import urljoin

from ...core.fetch import Fetcher
from ...javascript import Call, Member, Name, Obj, Reader, ScriptError, Skipped, Spread
from .auth import ROOT

#: The sign-in page: the app's shell, the same for everyone.
SHELL = f"{ROOT}/giris"

#: A string literal as the build writes one.
STRING = r"(?:`(?:[^`\\]|\\.)*`|\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*')"

_ENTRY = re.compile(r'<script type="module"[^>]*\ssrc="(/[^"]+\.js)"')
_ENGLISH = re.compile(
    r'"\./locales/en\.json":\(\)=>[\w$]+\(\(\)=>import\(([`"\'])([^`"\']+)\1\)'
)
_NAME = re.compile(r"(?:[^\W\d]|\$)[\w$]*")
_EXPORT = re.compile(r"export\{([^}]*)\};?\s*")
_EXPORTED = re.compile(r"([\w$]+) as ([\w$]+)")
#: What the app drops from a string it has no translation for.
_CONTEXT = re.compile(r" \[[^\]]+\]$")
_PLACEHOLDER = re.compile(r"\{(\w+)\}")
#: A ``{name}`` left unfilled, or the start of a plural (``{n, plural, …}``).
_UNFILLED = re.compile(r"\{\w+[,}]")
#: What may follow a value read from the script: a comma, a semicolon or the
#: end of a field's text. After anything else, even ``)`` or ``}``, code may
#: change the value (``(Ol=[…]).reverse()``).
_END = re.compile(r"[,;]|$")


def shape(template: str) -> str:
    """A pattern for the start of a literal like ``template``, ``@`` for any string."""
    return STRING.join(re.escape(part) for part in template.split("@"))


def _value_at(text: str, at: int, what: str, keep: frozenset[str] | None = None) -> Any:
    """The value at ``at`` in ``text``, failing if ``_END`` does not follow it."""
    reader = Reader(text, at)
    try:
        value = reader.value(keep)
        if not _END.match(text, reader.pos):
            raise reader.fail("code follows the value")
    except ScriptError as exc:
        raise ScriptError(
            f"the ZetaChess script's {what} could not be read: {exc}"
        ) from None
    return value


def _spreads(value: Any) -> list[Spread]:
    if isinstance(value, Obj):
        return value.spreads
    if isinstance(value, list):
        return [item for item in value if isinstance(item, Spread)]
    return []


class App:
    """The entry script, and the English table the app shows it with."""

    def __init__(self, script: str, table: Mapping[str, str]) -> None:
        self.script = script
        self._table = dict(table)

    def english(self, text: str, **values: str) -> str:
        """``text`` as the app shows it in English, ``{name}`` from ``values``."""
        found = self._table.get(text) or _CONTEXT.sub("", text)
        if values:
            found = _PLACEHOLDER.sub(lambda m: values.get(m[1], m[0]), found)
        return found

    def translates(self, text: str) -> bool:
        """Whether the table has English for ``text``, as the app asks it."""
        return bool(self._table.get(text))

    def phrase(self, text: str, **values: str) -> str:
        """One of the app's own phrases, which pgn-dl names, in English.

        Unlike the app's material, a phrase the table lacks fails: the app has
        reworded it, and it would come out in Turkish. So does one the script
        no longer says as a string of its own: the table keeps phrases the app
        has stopped using, which would come out in their old wording. The whole
        script is searched, so a phrase dropped from one screen but said on
        another passes. English with a part pgn-dl does not fill, such as a
        plural, fails too.
        """
        if not self.translates(text):
            raise ScriptError(
                f"the ZetaChess English table has no English for {text!r}; "
                "the site has changed"
            )
        if not any(f"{quote}{text}{quote}" in self.script for quote in "`\"'"):
            raise ScriptError(
                f"the ZetaChess script no longer says {text!r}; the site has changed"
            )
        found = self.english(text, **values)
        if part := _UNFILLED.search(found):
            raise ScriptError(
                f"the ZetaChess English for {text!r} has a part pgn-dl does not "
                f"fill, {part[0]!r}; the site has changed"
            )
        return found

    def find(self, pattern: str, what: str) -> Any:
        """The one value of the shape ``pattern``, as plain data."""
        return self._one(self._declarations(pattern), pattern, what)

    def declared(self, name: str, pattern: str, what: str) -> Any:
        """The value declared as ``name`` with the shape ``pattern``."""
        found = self._declarations(pattern, re.escape(name))
        if not found:
            raise ScriptError(
                f"the ZetaChess script has no {what} named {name!r}; "
                "the site has changed"
            )
        return self._one(found, pattern, what)

    def every(self, pattern: str, what: str) -> list[tuple[str, Any]]:
        """Each value of the shape ``pattern``, with its name, in the script's order."""
        return [
            (name, self._read(at, pattern, what))
            for name, at in self._declarations(pattern)
        ]

    def object(
        self, pattern: str, what: str, fields: Mapping[str, str], **where: str
    ) -> dict[str, Any]:
        """The one object of the shape ``pattern`` with ``where``, read as ``fields``.

        ``fields`` gives each field's value a shape. A field may write its
        value in place or name one declared elsewhere (``items:Ol``), as the
        app's configs do; a named value is the one declared under that name with
        that shape. ``where`` gives some of those fields the values the object
        is told apart by, and they are read first: of another object, only its
        keys, its spreads and its ``where`` fields are read. Fields not in
        ``fields`` are passed over unread. If anything is spread into an object
        of the shape, every lookup fails, rather than work out which fields
        come from the spread.
        """
        found = []
        for name, at in self._declarations(pattern):
            candidate = f"{what} candidate {name}"
            try:
                read = Reader(self.script, at).entries(frozenset())
            except ScriptError as exc:
                raise ScriptError(
                    f"the ZetaChess script's {candidate} could not be read: {exc}"
                ) from None
            if read.spreads:
                raise ScriptError(
                    f"the ZetaChess script's {candidate} has a spread, which could "
                    "change its fields; the site has changed"
                )
            whole = read.fields()
            if all(
                key in whole
                and self._field(whole[key], fields[key], candidate, key) == value
                for key, value in where.items()
            ):
                found.append(at)
        if not found:
            raise ScriptError(
                f"the ZetaChess script has no {what}; the site has changed"
            )
        if len(found) > 1:
            raise ScriptError(
                f"more than one value in the ZetaChess script could be its {what}; "
                "the site has changed"
            )
        whole = _value_at(self.script, found[0], what, frozenset()).fields()
        return {
            key: self._field(skipped, fields[key], what, key)
            for key, skipped in whole.items()
            if key in fields
        }

    def root(self, pattern: str, what: str) -> Any:
        """The value of the shape ``pattern`` not spread into another of that shape."""
        found = self._declarations(pattern)
        spread = {
            entry.value.path[0]
            for _, at in found
            for entry in _spreads(Reader(self.script, at).value(frozenset()))
            if isinstance(entry.value, Name)
        }
        return self._one(
            [(name, at) for name, at in found if name not in spread], pattern, what
        )

    def _field(self, skipped: Skipped, pattern: str, what: str, key: str) -> Any:
        """An object's field, passed over at first, read with the shape ``pattern``."""
        what = f"{what}'s {key}"
        value = _value_at(skipped.text, 0, what)
        if isinstance(value, Name) and len(value.path) == 1:
            return self.declared(value.path[0], pattern, what)
        return self._plain(value, pattern, what)

    def _declarations(
        self, pattern: str, name: str = r"[\w$]+"
    ) -> list[tuple[str, int]]:
        """Each ``name=`` whose value starts as ``pattern``: the name, and where."""
        declared = re.finditer(rf"(?<![\w$.])({name})=(?={pattern})", self.script)
        return [(m[1], m.end()) for m in declared]

    def _one(self, found: list[tuple[str, int]], pattern: str, what: str) -> Any:
        if not found:
            raise ScriptError(
                f"the ZetaChess script has no {what}; the site has changed"
            )
        if len(found) > 1:
            names = ", ".join(name for name, _ in found)
            raise ScriptError(
                f"more than one value in the ZetaChess script could be its {what} "
                f"({names}); the site has changed"
            )
        return self._read(found[0][1], pattern, what)

    def _read(self, at: int, pattern: str, what: str) -> Any:
        return self._plain(_value_at(self.script, at, what), pattern, what)

    def _plain(self, value: Any, pattern: str, what: str) -> Any:
        """``value`` as plain data, its spreads resolved with the same shape."""
        if value is None or isinstance(value, str | bool | int | float):
            return value
        if isinstance(value, list):
            items: list[Any] = []
            for item in value:
                if isinstance(item, Spread):
                    items.extend(self._spread(item, list, pattern, what))
                else:
                    items.append(self._plain(item, pattern, what))
            return items
        if isinstance(value, Obj):
            fields: dict[str, Any] = {}
            for entry in value.entries:
                if isinstance(entry, Spread):
                    fields.update(self._spread(entry, dict, pattern, what))
                elif not isinstance(entry[1], Skipped):  # a key not asked for
                    fields[entry[0]] = self._plain(entry[1], pattern, what)
            return fields
        # Moves are written as one string and split: `e4.e5.Nf3`.split(`.`).
        if (
            isinstance(value, Call)
            and isinstance(value.callee, Member)
            and value.callee.name == "split"
            and isinstance(value.callee.value, str)
            and len(value.args) == 1
            and isinstance(value.args[0], str)
            and value.args[0]
        ):
            return value.callee.value.split(value.args[0])
        raise ScriptError(
            f"a value in the ZetaChess script's {what} is not data: "
            f"{type(value).__name__}"
        )

    def _spread(self, spread: Spread, kind: type, pattern: str, what: str) -> Any:
        if not isinstance(spread.value, Name) or len(spread.value.path) != 1:
            raise ScriptError(
                f"a value in the ZetaChess script's {what} is not data: a spread"
            )
        found = self.declared(spread.value.path[0], pattern, what)
        if not isinstance(found, kind):
            raise ScriptError(
                f"the ZetaChess script spreads into its {what} a value of another kind"
            )
        return found


def read_english(chunk: str) -> dict[str, str]:
    """The English table: the chunk's default export, from Turkish to English.

    The chunk is one ``var`` statement and an export list. Some translations
    are variables of their own, which the table names.
    """
    reader = Reader(chunk)
    values: dict[str, Any] = {}
    try:
        reader.take("var ")
        while True:
            name = _NAME.match(chunk, reader.pos)
            if name is None:
                raise reader.fail("expected a name")
            reader.pos = name.end()
            reader.take("=")
            values[name.group()] = reader.value()
            if not reader.peek(","):
                break
            reader.take(",")
        reader.take(";")
    except ScriptError as exc:
        raise ScriptError(
            f"the ZetaChess English table is not in the shape pgn-dl reads: {exc}"
        ) from None
    export = _EXPORT.fullmatch(chunk, reader.pos)
    exported = {
        alias: local for local, alias in _EXPORTED.findall(export[1] if export else "")
    }
    table = values.get(exported.get("default", ""))
    if export is None or not isinstance(table, Obj) or table.spreads:
        raise ScriptError(
            "the ZetaChess English table is not in the shape pgn-dl reads"
        )
    english: dict[str, str] = {}
    for key, value in table.fields().items():
        if isinstance(value, Name) and len(value.path) == 1:
            value = values.get(value.path[0])
        if not isinstance(value, str):
            raise ScriptError(
                f"the ZetaChess English table's entry for {key!r} is not text"
            )
        english[key] = value
    return english


async def fetch_app(fetcher: Fetcher) -> App:
    """The app as the shell loads it: its entry script and English table."""
    entry = _ENTRY.search(await fetcher.get_text(SHELL, headers={}))
    if entry is None:
        raise ScriptError(
            "found no entry script on zetachess.com; the site has changed"
        )
    entry_url = urljoin(SHELL, entry[1])
    script = await fetcher.get_text(entry_url, headers={})
    english = _ENGLISH.search(script)
    if english is None:
        raise ScriptError(
            "the ZetaChess script names no English table; the site has changed"
        )
    chunk = await fetcher.get_text(urljoin(entry_url, english[2]), headers={})
    return App(script, read_english(chunk))
