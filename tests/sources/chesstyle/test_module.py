"""A module walked and run: its bindings, pushes and exports, what its arrow
functions and its string and array methods build, and the chess.js helpers run
with python-chess. Each module is invented, a few statements in the live
minified format."""

from __future__ import annotations

import re

import chess
import pytest

from pgn_dl.javascript import ScriptError, Template
from pgn_dl.sources.chesstyle.module import Module

#: The two chess.js helpers and the standard position, as a build writes them.
CHESS = (
    'import{C as j}from"./chess-vendor-Bk7btmKx.js";const l=new j().fen();'
    "function i(o,s=l){const r=new j(s);for(const h of o.split(/\\s+/)"
    ".filter(Boolean))r.move(h);return r.fen()}"
    "function re(o,s){const r=new j(s);return o.split(/\\s+/).filter(Boolean)"
    '.map(h=>{const c=r.move(h);return c.from+c.to+(c.promotion||"")})}'
)
#: The same, from a build that named everything differently.
RENAMED = (
    'import{C as Q}from"./chess-vendor-Bk7btmKx.js";const $s=new Q().fen();'
    "function _p(a,b=$s){const c=new Q(b);for(const d of a.split(/\\s+/)"
    ".filter(Boolean))c.move(d);return c.fen()}"
    "function u(a,b){const c=new Q(b);return a.split(/\\s+/).filter(Boolean)"
    '.map(d=>{const e=c.move(d);return e.from+e.to+(e.promotion||"")})}'
)
LONE_KINGS = "7k/8/8/8/8/8/8/7K w - - 0 1"


def value(script: str, name: str = "x") -> object:
    return Module(script).value(name)


@pytest.mark.parametrize(
    ("script", "expected"),
    [
        ('const x="a";', "a"),
        ("let a=1,x=[a,2];", [1, 2]),
        ('var x={k:"v",n:!0,o:{...y}},y={m:1};', {"k": "v", "n": True, "o": {"m": 1}}),
        ("const y=[2,3],x=[1,...y];", [1, 2, 3]),
        ("const x=`plain\nlines`;", "plain\nlines"),
    ],
)
def test_a_binding_is_the_value_it_is_given(script: str, expected: object) -> None:
    assert value(script) == expected


def test_only_the_bindings_asked_for_are_read() -> None:
    module = Module("const x=1,y=no(such).thing[at];")
    assert module.value("x") == 1
    with pytest.raises(ScriptError, match="unreadable value"):
        module.value("y")


def test_functions_and_classes_are_passed_over_by_their_brackets() -> None:
    script = (
        'function f(a){if(a){return"}"}return{}}async function g(){await f(1)}'
        "class K extends B{m(){return[1]}}const x=2,y=f(1);"
    )
    assert value(script) == 2
    with pytest.raises(ScriptError, match="calls f, a function pgn-dl cannot run"):
        value(script, "y")


def test_pushes_add_to_their_array_in_order() -> None:
    script = "const x=[1],y=[3,4];x.push(2,...y);x.push(5),x.push(6);"
    assert value(script) == [1, 2, 3, 4, 5, 6]
    assert value(script, "y") == [3, 4]


def test_a_push_onto_what_is_not_an_array_fails() -> None:
    with pytest.raises(ScriptError, match="pushes onto 'x', an object"):
        value("const x={};x.push(1);")


@pytest.mark.parametrize(
    "script",
    [
        "if(a){b()}const x=1;",
        "for(;;){}const x=1;",
        "export default 1;",
        "!0;",
        "let x=[1];x=[...x,2];",
        "const x=[1];a&&x.push(2);",
        "const x=[1];x.push(2).toString();",
        "const x={};Object.assign(x,{k:1});",
        "const x=[{k:1}];x.forEach(t=>Object.assign(t,{k:2}));",
    ],
)
def test_a_statement_that_could_hide_or_change_a_binding_fails_the_walk(
    script: str,
) -> None:
    with pytest.raises(ScriptError, match="unreadable statement"):
        Module(script)


def test_the_concept_reference_s_for_each_statements_are_passed_over() -> None:
    script = (
        "const x=[1];"
        "q.forEach(u=>{(u.conceptIds||[]).forEach(v=>{const w=p.find(z=>z.id===v);"
        "w&&(Array.isArray(w.practicePositionIds)||(w.practicePositionIds=[]),"
        "w.practicePositionIds.includes(u.id)||w.practicePositionIds.push(u.id))})});"
        "k.forEach(u=>{const v=m[u.id]||{};"
        "Object.assign(u,{examples:[],practicePositionIds:[],...v})});"
    )
    assert value(script) == [1]


SHAPED = 'const a=[{id:"one"}],b=[{id:"two"}],c=[1],d=[2];export{a as A,b,c as C};'


def test_an_export_is_found_by_the_shape_of_its_value() -> None:
    assert Module(SHAPED).export(re.compile(r"\[1"), "ones") == [1]


@pytest.mark.parametrize(
    ("shape", "message"),
    [
        (r"\[\{id:", "exports 2 values that look like things"),
        (r"\[2", "exports no values that look like things"),  # d is not exported
    ],
)
def test_an_export_not_found_once_fails(shape: str, message: str) -> None:
    with pytest.raises(ScriptError, match=message):
        Module(SHAPED).export(re.compile(shape), "things")


def test_arrow_functions_fill_in_missing_arguments_from_their_defaults() -> None:
    script = (
        "const f=(a,b=a,c=[])=>({a:a,b:b,c:c}),x=[f(1),f(1,2,[3]),g(1)],g=(a,b)=>b;"
    )
    assert value(script) == [
        {"a": 1, "b": 1, "c": []},
        {"a": 1, "b": 2, "c": [3]},
        None,  # undefined, with no default
    ]


#: What the methods below are called on.
GIVEN = 'const y=[1,2],w="w - w",s="a b c d",t=["a","b"],'


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ('s.split(" ")', ["a", "b", "c", "d"]),
        ('s.split(" ").slice(1,3).join("-")', "b-c"),
        ("y.slice(1)", [2]),
        ("s.slice(-1)", "d"),
        ('w.replace("w","b")', "b - w"),  # the first match only
        ("t.map((e,n)=>({k:e,n:n}))", [{"k": "a", "n": 0}, {"k": "b", "n": 1}]),
        ("[1,2].map(e=>[e])", [[1], [2]]),
    ],
)
def test_string_and_array_methods(expression: str, expected: object) -> None:
    assert value(f"{GIVEN}x={expression};") == expected


@pytest.mark.parametrize(
    "expression",
    [
        "s.toUpperCase()",
        "t.join()",
        "t.join(1)",
        'y.join("-")',
        's.split("")',
        'w.replace("w","$&")',
        "y.map()",
        "y.slice(t)",
    ],
)
def test_a_method_this_cannot_run_fails(expression: str) -> None:
    with pytest.raises(ScriptError, match=r"calls \.\w+\(\) on"):
        value(f"{GIVEN}x={expression};")


def test_a_template_with_substitutions_is_kept_as_written() -> None:
    assert value("const n=1,x=`n${n+1}`;") == Template("`n${n+1}`")


@pytest.mark.parametrize(
    ("script", "message"),
    [
        ("const x=[...x];", "defines 'x' in terms of itself"),
        ("const x=nope;", "defines no value 'nope'"),
        ("const y={a:1},x=y.a;", "reads a property"),
        ("const y=1,x=y(2);", "calls y, a number"),
        ("const y=1,x=[...y];", "spreads a number in an array"),
    ],
)
def test_a_value_this_cannot_compute_fails(script: str, message: str) -> None:
    with pytest.raises(ScriptError, match=message):
        value(script)


def test_the_standard_position_is_chess_js_s() -> None:
    assert value(CHESS, "l") == chess.STARTING_FEN


def test_the_position_helper_plays_san_from_the_standard_position_by_default() -> None:
    script = CHESS + f'const x=[i("e4 e5"),i("Kh2","{LONE_KINGS}")];'
    assert value(script) == [
        "rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2",
        "7k/8/8/8/8/8/7K/8 b - - 1 1",
    ]


def test_an_undefined_position_takes_the_helper_s_default() -> None:
    script = CHESS.replace("const l=new j().fen();", f'const l="{LONE_KINGS}";')
    # The arrow passes its missing argument on as undefined.
    script += 'const w=(m,f)=>i(m,f),x=w("Kg2");'
    assert value(script) == "7k/8/8/8/8/8/6K1/8 b - - 1 1"


def test_the_line_helper_gives_san_as_uci() -> None:
    script = CHESS + 'const x=re("e8=Q+  Kh7","7k/4P3/8/8/8/8/8/K7 w - - 0 1");'
    assert value(script) == ["e7e8q", "h8h7"]
    # Without a position, chess.js starts from the standard one.
    assert value(CHESS + 'const x=re("e4 e5");') == ["e2e4", "e7e5"]


def test_the_chess_helpers_are_known_by_what_they_do_not_by_name() -> None:
    script = 'const x=[@p("e4 e5"),@l("e4",@s)];'
    assert value(
        RENAMED + script.replace("@p", "_p").replace("@l", "u").replace("@s", "$s")
    ) == value(CHESS + script.replace("@p", "i").replace("@l", "re").replace("@s", "l"))


def test_a_helper_that_does_something_else_is_not_run() -> None:
    script = CHESS.replace("r.move(h);return r.fen()", "r.move(h,!0);return r.fen()")
    with pytest.raises(ScriptError, match="calls i, a function pgn-dl cannot run"):
        value(script + 'const x=i("e4");')


@pytest.mark.parametrize(
    ("call", "message"),
    [
        ('i("e4 e4")', "plays 'e4', illegal in rnbqkbnr/pppppppp/8/8/4P3/"),
        ('re("Kh9","7k/8/8/8/8/8/8/7K w - - 0 1")', "plays 'Kh9', illegal in 7k/"),
        ('i("e4","not a position")', "gives i an unreadable position 'not a position'"),
        ("i(1)", "gives i something other than moves"),
    ],
)
def test_a_move_the_position_does_not_allow_fails(call: str, message: str) -> None:
    with pytest.raises(ScriptError, match=message):
        value(CHESS + f"const x={call};")
