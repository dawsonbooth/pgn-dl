"""Reading data out of minified JavaScript.

Some sites compile their content into their scripts instead of serving it as
data. Lichess Learn's stages, for one, are object literals in one of the Learn
page's modules, such as

    {key:"bishop",title:i18n.learn.theBishop,...,levels:[{goal:i18n.learn.
    grabAllTheStars,fen:"8/8/8/8/8/5B2/8/8 w - -",apples:"d5 g8",nbMoves:2,
    shapes:[n("f3d5"),n("d5g8")]},...].map(t),complete:...}

This reads that much JavaScript and no more: strings and template literals,
numbers, ``!0``, ``!1`` and ``void 0``, arrays and objects with spreads, names
and member chains such as ``i18n.learn.theBishop``, calls anywhere along them
or after a string or template literal, as in ``s.split(" ").slice(0,4)`` and
``"e4 e5".split(" ")``, arrow functions with default parameters and one
expression for a body, and an array's ``.map(...)``. A template literal with
substitutions is kept as written. A value under a key the caller has no use
for (a level's ``success`` test, say) is skipped over by its brackets rather
than read, so the code in those values never has to be understood. One the
caller does need that is anything else fails, naming where: guessing at it
would put wrong positions in files a later run treats as done. It is not in
``core`` because only the sources that read a site's scripts use it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .core.fetch import FetchError


class ScriptError(FetchError):
    """The script is not in the shape this reader understands."""


@dataclass(frozen=True)
class Name:
    """A name or member chain, e.g. ``("i18n", "learn", "theBishop")``."""

    path: tuple[str, ...]


@dataclass(frozen=True)
class Call:
    callee: Name | Member
    args: tuple[Any, ...]


@dataclass(frozen=True)
class Member:
    """A property of a value other than a name, e.g. ``f(x).y``."""

    value: Any
    name: str


@dataclass(frozen=True)
class Spread:
    value: Any  # a Name, or a Call such as ``defaults()``


@dataclass(frozen=True)
class Arrow:
    params: tuple[str, ...]
    body: Any
    defaults: dict[str, Any] = field(default_factory=dict)  # by parameter


@dataclass(frozen=True)
class Mapped:
    """``array.map(fn)``."""

    array: list[Any]
    fn: Any  # a Name or an Arrow


@dataclass(frozen=True)
class Template:
    """A template literal with substitutions, as written."""

    text: str


@dataclass(frozen=True)
class Skipped:
    """A value this reader was told it need not understand."""

    text: str


@dataclass(frozen=True)
class Obj:
    """An object literal as written: ``(key, value)`` pairs and spreads, in order."""

    entries: tuple[tuple[str, Any] | Spread, ...]

    @property
    def spreads(self) -> list[Spread]:
        return [e for e in self.entries if isinstance(e, Spread)]

    def fields(self) -> dict[str, Any]:
        """The key-value entries, later ones winning as in JavaScript."""
        return {e[0]: e[1] for e in self.entries if not isinstance(e, Spread)}


#: A letter of any writing system, ``_`` or ``$``, then anything up to
#: whitespace or other ASCII punctuation: names in some writing systems contain
#: marks that are not letters, such as Devanagari's vowel signs.
_NAME = re.compile(r"(?:[^\W\d]|\$)[^\s!-#%-/:-@\[-^`{-~]*")
_INDEX = re.compile(r"\d+")
_NUMBER = re.compile(r"-?(?:\d+(?:\.\d+)?|\.\d+)(?:e[+-]?\d+)?")
_VOID = re.compile(r"void 0(?![\w$])")
_ESCAPE = re.compile(
    r"\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|.)", re.DOTALL
)
_ESCAPES = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": "\v", "0": "\0"}
_OPENERS = {"(": ")", "[": "]", "{": "}"}
#: An escape or a substitution's opening in a template literal's body.
_TEMPLATE_PART = re.compile(r"\\.|\$\{", re.DOTALL)


def _unescape(m: re.Match[str]) -> str:
    code = m.group(1)
    if code.startswith("u{"):
        return chr(int(code[2:-1], 16))
    if len(code) > 1:  # \uXXXX or \xXX
        return chr(int(code[1:], 16))
    return _ESCAPES.get(code, code)


class Reader:
    """A cursor over ``text``, reading one value at a time."""

    def __init__(self, text: str, pos: int = 0) -> None:
        self.text = text
        self.pos = pos

    def fail(self, what: str) -> ScriptError:
        snippet = self.text[self.pos : self.pos + 40]
        return ScriptError(f"{what} at offset {self.pos} ({snippet!r})")

    def peek(self, token: str) -> bool:
        return self.text.startswith(token, self.pos)

    def take(self, token: str) -> None:
        if not self.peek(token):
            raise self.fail(f"expected {token!r}")
        self.pos += len(token)

    def value(self, keep: frozenset[str] | None = None) -> Any:
        """The value at the cursor. ``keep`` limits which object keys are read."""
        text, pos = self.text, self.pos
        if pos >= len(text):
            raise self.fail("unexpected end of script")
        ch = text[pos]
        if ch in "\"'":
            return self._calls(self._string(), keep)
        if ch == "`":
            return self._calls(self._template(), keep)
        if ch == "[":
            items = self._list("]", keep)
            if self.peek(".map("):
                self.take(".map(")
                fn = self.value(keep)
                self.take(")")
                return Mapped(items, fn)
            return items
        if ch == "{":
            return self.entries(keep)
        if text.startswith("!0", pos) or text.startswith("!1", pos):
            self.pos += 2
            return text[pos + 1] == "0"
        if ch == "(":
            return self._parenthesized(keep)
        if m := _VOID.match(text, pos):
            self.pos = m.end()
            return None
        if m := _NUMBER.match(text, pos):
            self.pos = m.end()
            number = m.group()
            return float(number) if "." in number or "e" in number else int(number)
        if m := _NAME.match(text, pos):
            self.pos = m.end()
            if self.peek("=>"):  # e=>body
                self.take("=>")
                return Arrow((m.group(),), self.value(keep))
            path = [m.group()]
            while self.peek(".") and (n := _NAME.match(text, self.pos + 1)):
                path.append(n.group())
                self.pos = n.end()
            name = Name(tuple(path))
            if not self.peek("("):
                return name
            return self._calls(Call(name, tuple(self._list(")", keep))), keep)
        raise self.fail("unreadable value")

    def _calls(self, value: Any, keep: frozenset[str] | None) -> Any:
        """``value`` with the properties and calls written after it."""
        while self.peek(".") and (n := _NAME.match(self.text, self.pos + 1)):
            self.pos = n.end()
            value = Member(value, n.group())
            if self.peek("("):
                value = Call(value, tuple(self._list(")", keep)))
        return value

    def entries(self, keep: frozenset[str] | None = None) -> Obj:
        """An object literal. Values under keys outside ``keep`` are skipped."""
        self.take("{")
        found: list[tuple[str, Any] | Spread] = []
        while not self.peek("}"):
            if self.peek("..."):
                self.take("...")
                found.append(Spread(self.value(keep)))
            else:
                key = self._key()
                self.take(":")
                if keep is None or key in keep:
                    found.append((key, self.value(keep)))
                else:
                    found.append((key, self.skip()))
            if not self.peek(","):
                break
            self.take(",")
        self.take("}")
        return Obj(tuple(found))

    def skip(self) -> Skipped:
        """Pass over one value whatever it is, by its brackets and strings."""
        text, start = self.text, self.pos
        closing: list[str] = []
        pos = start
        while pos < len(text):
            ch = text[pos]
            if ch in "\"'`":
                pos = self._string_end(pos)
                continue
            if ch in _OPENERS:
                closing.append(_OPENERS[ch])
            elif ch in ")]}":
                if not closing:
                    break
                if closing.pop() != ch:
                    raise self.fail("unbalanced brackets")
            elif ch in ",;" and not closing:
                break
            pos += 1
        if closing:
            raise self.fail("unexpected end of script")
        self.pos = pos
        return Skipped(text[start:pos])

    def skip_bracketed(self) -> None:
        """Pass over the brackets that open at the cursor and what is between them."""
        closer = _OPENERS.get(self.text[self.pos : self.pos + 1])
        if closer is None:
            raise self.fail("expected a bracket")
        self.pos += 1
        self.skip()
        while self.peek(",") or self.peek(";"):
            self.pos += 1
            self.skip()
        self.take(closer)

    def _key(self) -> str:
        if self.text[self.pos] in "\"'":
            return self._string()
        m = _NAME.match(self.text, self.pos) or _INDEX.match(self.text, self.pos)
        if m is None:
            raise self.fail("unreadable key")
        self.pos = m.end()
        return m.group()

    def _list(self, end: str, keep: frozenset[str] | None) -> list[Any]:
        self.pos += 1  # past the opening bracket
        items: list[Any] = []
        while not self.peek(end):
            if self.peek("..."):
                self.take("...")
                items.append(Spread(self.value(keep)))
            else:
                items.append(self.value(keep))
            if not self.peek(","):
                break
            self.take(",")
        self.take(end)
        return items

    def _parenthesized(self, keep: frozenset[str] | None) -> Any:
        """An arrow's parameters, or a value in parentheses."""
        after = Reader(self.text, self.pos)
        after.skip_bracketed()
        self.take("(")
        if not after.peek("=>"):
            value = self.value(keep)
            self.take(")")
            return value
        params, defaults = [], {}
        while not self.peek(")"):
            m = _NAME.match(self.text, self.pos)
            if m is None:
                raise self.fail("unreadable parameter")
            self.pos = m.end()
            params.append(m.group())
            if self.peek("="):
                self.take("=")
                defaults[m.group()] = self.value(keep)
            if not self.peek(","):
                break
            self.take(",")
        self.take(")=>")
        return Arrow(tuple(params), self.value(keep), defaults)

    def _string(self) -> str:
        start = self.pos
        end = self._string_end(start)
        self.pos = end
        return _ESCAPE.sub(_unescape, self.text[start + 1 : end - 1])

    def _template(self) -> str | Template:
        start = self.pos
        end = self._string_end(start)
        self.pos = end
        body = self.text[start + 1 : end - 1]
        if any(m.group() == "${" for m in _TEMPLATE_PART.finditer(body)):
            return Template(self.text[start:end])
        return _ESCAPE.sub(_unescape, body)

    def _string_end(self, pos: int) -> int:
        """The offset just past the string literal starting at ``pos``."""
        quote, text = self.text[pos], self.text
        pos += 1
        while pos < len(text):
            ch = text[pos]
            if ch == "\\":
                pos += 2
                continue
            if ch == quote:
                return pos + 1
            if quote == "`" and text.startswith("${", pos):
                inner = Reader(text, pos + 2)
                inner.skip()
                pos = inner.pos
                if not text.startswith("}", pos):
                    raise inner.fail("unclosed template substitution")
            pos += 1
        raise self.fail("unterminated string")
