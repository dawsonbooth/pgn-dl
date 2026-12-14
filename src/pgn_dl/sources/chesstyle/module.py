"""A Chesstyle content module, walked and run as far as its content needs.

Chesstyle compiles its content into its scripts as code (see ``bundle.py``).
The curriculum is built by helper functions as the module loads, with chess.js
computing positions from moves, as in

    import{C as j}from"./chess-vendor-Bk7btmKx.js";const se=1,l=new j().fen();
    function i(o,s=l){...}...const e=(o,s,r,h=[])=>({type:"teach",title:o,
    body:s,fen:r,demonstration:h}),...,U=i(O),...

so a module is walked rather than read as one value. Its top level is a list of
statements: bindings (``const``, ``let``, ``var``, ``function``, ``class``),
imports, export lists, and calls to ``name.push(...)``. A push is kept, as part
of that name's array from the start: a copy made of the array before the push
would have the pushed items too. The concept reference's two ``forEach``
statements are recognised by their whole text and passed over: one fills in
each concept's ``practicePositionIds`` and the other the site's older lessons,
neither of which pgn-dl reads. Any other statement (an ``if``, a loop, an
assignment, a call to anything else) fails the walk, since passing over it by
its brackets could pass over a binding, or a change to one.

A binding is read (see ``javascript.py``) and run only when something asks for
its value, so the code in the bindings nothing needs, the site's own functions
among them, never has to be understood. Running covers what the content is
built with: literals, spreads, arrow functions with default parameters, an
array's ``map``, ``slice`` and ``join``, and a string's ``split``, ``slice``
and ``replace``. The two chess.js helpers, one giving the position SAN moves
reach and the other the moves as UCI, are recognised by their whole
definitions and run with python-chess, as is the standard position,
``new Chess().fen()``. Anything else a needed binding asks for fails, naming
it: a position computed wrong would be written as if it were right. A template
literal with substitutions is kept as written, and fails only where its value
is used.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import chess

from ...javascript import (
    Arrow,
    Call,
    Mapped,
    Member,
    Name,
    Obj,
    Reader,
    ScriptError,
    Spread,
    Template,
)

_NAME = re.compile(r"[A-Za-z_$][\w$]*")
_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
_IMPORT = re.compile(r"""import\s*(?:[\w$*{}\s,]*?from\s*)?(?:"[^"]*"|'[^']*')\s*;?""")
_EXPORT = re.compile(r"export\s*\{([^}]*)\}\s*;?")
_EXPORTED = re.compile(r"\s*([\w$]+)(?:\s+as\s+([\w$]+))?\s*")
_DECLARATION = re.compile(r"(?:const|let|var)\s+")
_FUNCTION = re.compile(r"(?:async\s+)?function\s*\*?\s*([\w$]+)\s*(?=\()")
_CLASS = re.compile(r"class\s+[\w$]+[^{]*(?=\{)")
_PUSH = re.compile(r"([\w$]+)\.push(?=\()")
#: The concept reference's two ``forEach`` statements, ``@`` for any name.
_FOR_EACH = re.compile(
    "|".join(
        re.escape(code).replace("@", r"[\w$]+")
        for code in (
            (
                "@.forEach(@=>{(@.conceptIds||[]).forEach(@=>{"
                "const @=@.find(@=>@.id===@);@&&(Array.isArray(@.practicePositionIds)"
                "||(@.practicePositionIds=[]),@.practicePositionIds.includes(@.id)"
                "||@.practicePositionIds.push(@.id))})})"
            ),
            (
                "@.forEach(@=>{const @=@[@.id]||{};"
                "Object.assign(@,{examples:[],practicePositionIds:[],...@})})"
            ),
        )
    )
)

#: chess.js's standard position: ``new Chess().fen()``.
_START = re.compile(r"new [\w$]+\(\)\.fen\(\)")
#: The helper playing SAN moves from a position, the standard one by default:
#: ``function i(o,s=l){const r=new j(s);for(const h of o.split(/\s+/)
#: .filter(Boolean))r.move(h);return r.fen()}``.
_POSITION = re.compile(
    r"function [\w$]+\(([\w$]+),([\w$]+)=([\w$]+)\)\{const ([\w$]+)=new [\w$]+\(\2\);"
    r"for\(const ([\w$]+) of \1\.split\(/\\s\+/\)\.filter\(Boolean\)\)\4\.move\(\5\);"
    r"return \4\.fen\(\)\}"
)
#: The helper giving SAN moves from a position as UCI.
_LINE = re.compile(
    r"function [\w$]+\(([\w$]+),([\w$]+)\)\{const ([\w$]+)=new [\w$]+\(\2\);"
    r"return \1\.split\(/\\s\+/\)\.filter\(Boolean\)\.map\(([\w$]+)=>\{"
    r"const ([\w$]+)=\3\.move\(\4\);"
    r'return \5\.from\+\5\.to\+\(\5\.promotion\|\|""\)\}\)\}'
)


@dataclass(frozen=True)
class _Closure:
    """An arrow function, with the parameters in scope where it was made."""

    arrow: Arrow
    scope: dict[str, Any]


#: A function run in Python, given its arguments.
_Native = Callable[[list[Any]], Any]


def _space(text: str, pos: int) -> int:
    """The offset of the first character at or after ``pos`` that is not a space."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    return pos


def _past(text: str, pos: int) -> int:
    """The offset past the brackets that open at ``pos``."""
    reader = Reader(text, pos)
    reader.skip_bracketed()
    return reader.pos


def _kind(value: Any) -> str:
    """What a value is, in JavaScript's words, for a message."""
    if isinstance(value, str):
        return "a string"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, list):
        return "an array"
    if isinstance(value, dict):
        return "an object"
    if value is None:
        return "undefined"
    return (
        "a function" if isinstance(value, _Closure) or callable(value) else "a template"
    )


def _play(moves: Any, fen: Any, helper: str) -> tuple[chess.Board, list[chess.Move]]:
    """What chess.js does for the helpers: ``moves``, SAN, played from ``fen``."""
    if not isinstance(moves, str) or not isinstance(fen, (str, type(None))):
        raise ScriptError(
            f"Chesstyle's script gives {helper} something other than moves"
        )
    try:
        # chess.js starts from the standard position when given none.
        board = chess.Board(chess.STARTING_FEN if fen is None else fen)
    except ValueError:
        raise ScriptError(
            f"Chesstyle's script gives {helper} an unreadable position {fen!r}"
        ) from None
    played = []
    for san in moves.split():
        try:
            played.append(board.push_san(san))
        except ValueError:
            raise ScriptError(
                f"Chesstyle's script plays {san!r}, illegal in {board.fen()}"
            ) from None
    return board, played


def string(value: Any, what: str) -> str:
    """``value`` stripped, failing unless it is a string with text in it."""
    if not isinstance(value, str) or not value.strip():
        raise ScriptError(f"{what} is not a string")
    return value.strip()


def optional_string(value: Any, what: str) -> str:
    """Text the content may leave out or leave empty, as ``""`` when it does."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    return string(value, what)


def strings(value: Any, what: str) -> tuple[str, ...]:
    """A list of text the content may leave out, as ``()`` when it does."""
    if value is None:
        return ()
    if not isinstance(value, list):
        raise ScriptError(f"expected a list of strings for {what}")
    return tuple(string(item, f"one of {what}") for item in value)


class Module:
    """A module's top level, and the values of its bindings once it has run."""

    def __init__(self, script: str) -> None:
        self.script = script
        self._bindings: dict[str, tuple[int, int]] = {}  # name -> its value's text
        self._functions: dict[str, str] = {}  # name -> its whole definition
        self._pushes: dict[str, list[int]] = {}  # name -> where each push starts
        self._exports: dict[str, str] = {}  # exported name -> local name
        self._values: dict[str, Any] = {}
        self._running: set[str] = set()
        self._walk()

    def export(self, shape: re.Pattern[str], what: str) -> Any:
        """The value of the one export whose value, as written, starts with ``shape``.

        Minification renames every binding from one build to the next, so the
        content is found by what it looks like. ``what`` names it in a failure.
        """
        found = {
            local
            for local in self._exports.values()
            if local in self._bindings and shape.match(self._text(local))
        }
        if len(found) != 1:
            many = len(found) or "no"
            raise ScriptError(
                f"Chesstyle's script exports {many} values that look like {what}"
            )
        return self.value(found.pop())

    def value(self, name: str) -> Any:
        """The value of binding ``name`` once the module has run, its pushes included.

        An object is a ``dict`` and an array a ``list``; ``undefined`` is ``None``.
        """
        if name in self._values:
            return self._values[name]
        if name not in self._bindings:
            raise ScriptError(f"Chesstyle's script defines no value {name!r}")
        if name in self._running:
            raise ScriptError(f"Chesstyle's script defines {name!r} in terms of itself")
        self._running.add(name)
        try:
            start, end = self._bindings[name]
            if _START.fullmatch(self.script, start, end):
                value = chess.STARTING_FEN
            else:
                value = self._evaluate(self._read(start, end), {})
            for at in self._pushes.get(name, ()):
                call = Reader(self.script, at).value()
                if not isinstance(value, list):
                    raise ScriptError(
                        f"Chesstyle's script pushes onto {name!r}, {_kind(value)}"
                    )
                value.extend(self._items(call.args, {}))
        finally:
            self._running.discard(name)
        self._values[name] = value
        return value

    # Walking the top level.

    def _walk(self) -> None:
        """Note where each binding's value is, and each function, push and export."""
        text, pos = self.script, 0
        while (pos := _space(text, pos)) < len(text):
            if text[pos] == ";":
                pos += 1
            elif m := (
                _COMMENT.match(text, pos)
                or _IMPORT.match(text, pos)
                or _FOR_EACH.match(text, pos)
            ):
                pos = m.end()
            elif m := _EXPORT.match(text, pos):
                for entry in m.group(1).split(","):
                    if (e := _EXPORTED.fullmatch(entry)) is None:
                        raise Reader(text, pos).fail("unreadable export")
                    self._exports[e.group(2) or e.group(1)] = e.group(1)
                pos = m.end()
            elif m := _FUNCTION.match(text, pos):
                # Past the parameters, then the body.
                end = _past(text, _space(text, _past(text, m.end())))
                self._functions[m.group(1)] = text[pos:end]
                pos = end
            elif m := _CLASS.match(text, pos):
                pos = _past(text, m.end())  # no content is built with a class
            elif m := _DECLARATION.match(text, pos):
                pos = self._declare(m.end())
            else:
                pos = self._push(pos)

    def _declare(self, pos: int) -> int:
        """Note each ``name=value`` of a declaration; the offset past them."""
        text = self.script
        while True:
            m = _NAME.match(text, pos)
            if m is None:
                raise Reader(text, pos).fail("unreadable declaration")
            pos = _space(text, m.end())
            # ``let x;`` gives no value, so there is nothing to note.
            if text.startswith("=", pos):
                start = _space(text, pos + 1)
                reader = Reader(text, start)
                reader.skip()
                self._bindings[m.group()] = (start, reader.pos)
                pos = _space(text, reader.pos)
            if not text.startswith(",", pos):
                return pos
            pos = _space(text, pos + 1)

    def _push(self, pos: int) -> int:
        """Note each ``name.push(...)`` of a statement; the offset past them."""
        text = self.script
        while True:
            m = _PUSH.match(text, pos)
            if m is None:
                raise Reader(text, pos).fail("unreadable statement")
            self._pushes.setdefault(m.group(1), []).append(pos)
            # Anything after the push other than a comma starts the next
            # statement, so ``x.push(1).length`` fails at ``.length``.
            pos = _space(text, _past(text, m.end()))
            if not text.startswith(",", pos):
                return pos
            pos = _space(text, pos + 1)

    # Running.

    def _text(self, name: str) -> str:
        start, end = self._bindings[name]
        return self.script[start:end]

    def _read(self, start: int, end: int) -> Any:
        """The expression written from ``start`` to ``end``, read to its end."""
        reader = Reader(self.script, start)
        node = reader.value()
        if reader.pos != end:
            raise reader.fail("unreadable value")
        return node

    def _evaluate(self, node: Any, scope: dict[str, Any]) -> Any:
        """What ``node`` computes, with the parameters in ``scope``."""
        if isinstance(node, (str, int, float, Template)):  # bool is an int
            return node
        if isinstance(node, list):
            return self._items(node, scope)
        if isinstance(node, Obj):
            built: dict[str, Any] = {}
            for entry in node.entries:
                if isinstance(entry, Spread):
                    spread = self._evaluate(entry.value, scope)
                    if not isinstance(spread, dict):
                        raise ScriptError(
                            f"Chesstyle's script spreads {_kind(spread)} in an object"
                        )
                    built.update(spread)
                else:
                    built[entry[0]] = self._evaluate(entry[1], scope)
            return built
        if isinstance(node, Name) and len(node.path) == 1:
            return self._lookup(node.path[0], scope)
        if isinstance(node, Arrow):
            return _Closure(node, scope)
        if isinstance(node, Mapped):
            fn = self._evaluate(node.fn, scope)
            return self._method(self._items(node.array, scope), "map", [fn])
        if isinstance(node, Call):
            # ``f(x)`` calls a function. ``a.b(x)`` and ``f(x).b(y)`` call method
            # ``b`` of what comes before it.
            args = self._items(node.args, scope)
            callee = node.callee
            if isinstance(callee, Name) and len(callee.path) == 1:
                fn = self._lookup(callee.path[0], scope)
                return self._invoke(fn, args, callee.path[0])
            if isinstance(callee, Name):
                target = self._evaluate(Name(callee.path[:-1]), scope)
                return self._method(target, callee.path[-1], args)
            return self._method(self._evaluate(callee.value, scope), callee.name, args)
        if isinstance(node, (Name, Member)):
            raise ScriptError(
                f"Chesstyle's script reads a property pgn-dl cannot compute: {node}"
            )
        raise ScriptError(
            f"Chesstyle's script has a value pgn-dl cannot compute: {node}"
        )

    def _items(
        self, nodes: list[Any] | tuple[Any, ...], scope: dict[str, Any]
    ) -> list[Any]:
        """The values of an array's items or a call's arguments, spreads spread."""
        values = []
        for node in nodes:
            if not isinstance(node, Spread):
                values.append(self._evaluate(node, scope))
                continue
            spread = self._evaluate(node.value, scope)
            if not isinstance(spread, list):
                raise ScriptError(
                    f"Chesstyle's script spreads {_kind(spread)} in an array"
                )
            values.extend(spread)
        return values

    def _lookup(self, name: str, scope: dict[str, Any]) -> Any:
        # A parameter hides a binding of the module's with the same name.
        if name in scope:
            return scope[name]
        if name in self._functions:
            return self._native(name)
        return self.value(name)

    def _invoke(self, fn: Any, args: list[Any], name: str) -> Any:
        """``fn`` called with ``args``: an arrow function, or a helper run in Python."""
        if isinstance(fn, _Closure):
            scope = dict(fn.scope)
            # A missing argument is undefined, which takes the default; a
            # default may use the parameters before it.
            for index, param in enumerate(fn.arrow.params):
                arg = args[index] if index < len(args) else None
                if arg is None and param in fn.arrow.defaults:
                    arg = self._evaluate(fn.arrow.defaults[param], scope)
                scope[param] = arg
            return self._evaluate(fn.arrow.body, scope)
        if callable(fn):
            return fn(args)
        raise ScriptError(f"Chesstyle's script calls {name}, {_kind(fn)}")

    def _native(self, name: str) -> _Native:
        """A function of the module's, if it is one of the chess.js helpers."""
        definition = self._functions[name]
        if m := _POSITION.fullmatch(definition):
            default = m.group(3)

            def position(args: list[Any]) -> str:
                # An undefined position, given or missing, takes the default.
                fen = args[1] if len(args) > 1 else None
                if fen is None:
                    fen = self.value(default)
                board, _ = _play(args[0] if args else None, fen, name)
                return board.fen()

            return position
        if _LINE.fullmatch(definition):

            def line(args: list[Any]) -> list[str]:
                fen = args[1] if len(args) > 1 else None
                _, played = _play(args[0] if args else None, fen, name)
                return [move.uci() for move in played]

            return line
        raise ScriptError(
            f"Chesstyle's script calls {name}, a function pgn-dl cannot run"
        )

    def _method(self, target: Any, name: str, args: list[Any]) -> Any:
        """``target.name(...args)``, for the methods content is built with."""
        texts = len([arg for arg in args if isinstance(arg, str)])
        numbers = len([arg for arg in args if isinstance(arg, int)])
        if isinstance(target, list) and name == "map" and len(args) == 1:
            return [
                self._invoke(args[0], [item, n], "map") for n, item in enumerate(target)
            ]
        if isinstance(target, (list, str)) and name == "slice" and numbers == len(args):
            return target[args[0] if args else 0 : args[1] if len(args) > 1 else None]
        if (
            isinstance(target, list)
            and name == "join"
            and texts == len(args) == 1
            and all(isinstance(item, str) for item in target)
        ):
            return args[0].join(target)
        # Splitting on "" gives the characters, which Python's split refuses.
        if (
            isinstance(target, str)
            and name == "split"
            and texts == len(args) == 1
            and args[0]
        ):
            return target.split(args[0])
        # A string pattern replaces its first match. A "$" in the replacement
        # would start a pattern of its own, which this does not expand.
        if (
            isinstance(target, str)
            and name == "replace"
            and texts == len(args) == 2
            and "$" not in args[1]
        ):
            return target.replace(args[0], args[1], 1)
        raise ScriptError(
            f"Chesstyle's script calls .{name}() on {_kind(target)}, which pgn-dl "
            "cannot run"
        )
