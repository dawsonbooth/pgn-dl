"""The app's script and English table: found through the shell, values found
by their shape, and Turkish text looked up as the app looks it up."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import FetchError
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.bundle import (
    STRING,
    App,
    fetch_app,
    read_english,
    shape,
)
from pgn_dl.sources.zetachess.values import Unreadable, optional_text, text, texts

from .conftest import (
    ENGLISH,
    ENTRY,
    ROOT,
    SHELL,
    Raw,
    SiteFetcher,
    english_chunk,
    entry_script,
    js,
    phrases,
    site,
)

TABLE = {
    "Taşların yerleri": "Where the pieces stand",
    "Çatal": "Fork",
    "İleri [seviye]": "Advanced",
    "Burada {fall} yerine {defense} oynarsa": "If they play {defense} here instead of {fall}",
}

ITEMS = shape("[{id:@,term:@")
SCRIPTS = r"\{(?:\.\.\.[\w$]+,)*(?:" + STRING + r"|[\w$]+):\{start:"


def app(*declarations: str, table: dict[str, str] | None = None) -> App:
    return App(entry_script(*declarations), table or TABLE)


async def test_the_app_is_read_through_the_shell_without_a_session() -> None:
    fetcher = SiteFetcher(site(["Xe=1"], TABLE))
    found = await fetch_app(fetcher)
    assert fetcher.urls == [SHELL, ROOT + ENTRY, ROOT + ENGLISH]
    assert all(headers == {} for _, headers in fetcher.requests)
    assert found.english("Çatal") == "Fork"


async def test_a_shell_naming_no_entry_script_fails() -> None:
    pages = site(["Xe=1"]) | {SHELL: "<!doctype html><html></html>"}
    with pytest.raises(FetchError, match="found no entry script on zetachess.com"):
        await fetch_app(SiteFetcher(pages))


async def test_an_entry_script_naming_no_english_table_fails() -> None:
    pages = site(["Xe=1"]) | {ROOT + ENTRY: "var Xe=1;export{Xe as t};"}
    with pytest.raises(ScriptError, match="names no English table"):
        await fetch_app(SiteFetcher(pages))


def test_the_table_is_the_chunk_s_default_export_names_and_all() -> None:
    chunk = (
        'var ee=`watched`,te=`Your name`,ya={"/ yıl":`/ year`,Çalış:te,'
        'İzle:`Watch`,"a\\"b":ee};export{te as Adın,ya as default,ee as İzlendi};'
    )
    assert read_english(chunk) == {
        "/ yıl": "/ year",
        "Çalış": "Your name",
        "İzle": "Watch",
        'a"b': "watched",
    }


def test_the_fake_s_chunk_reads_back_as_its_table() -> None:
    assert read_english(english_chunk(TABLE)) == TABLE


@pytest.mark.parametrize(
    "chunk",
    [
        "var ya={a:`b`};export{ya as t};",
        "var ya={a:Missing};export{ya as default};",
        "var ya={a:`b`};function f(){}export{ya as default};",
    ],
)
def test_a_chunk_in_another_shape_fails(chunk: str) -> None:
    with pytest.raises(ScriptError, match="English table"):
        read_english(chunk)


def test_text_is_looked_up_as_the_app_looks_it_up() -> None:
    found = app()
    assert found.english("Taşların yerleri") == "Where the pieces stand"
    # A key with a context is looked up whole; without a translation the
    # context is dropped, as the app drops it.
    assert found.english("İleri [seviye]") == "Advanced"
    assert found.english("Geri [buton]") == "Geri"
    # Text the table does not have, such as a square's name, is kept.
    assert found.english("d1") == "d1"


def test_names_in_braces_are_filled_in_after_the_lookup() -> None:
    sentence = app().english(
        "Burada {fall} yerine {defense} oynarsa", fall="Nxe5", defense="d6"
    )
    assert sentence == "If they play d6 here instead of Nxe5"


def test_text_the_app_shows_is_looked_up_as_written_then_stripped() -> None:
    english = app(table={"Fil çıkar. ": "The bishop comes out. "}).english
    assert text("Fil çıkar. ", "a segment's text", english) == "The bishop comes out."
    assert text(" Kale\n", "a lesson's name", english) == "Kale"
    assert optional_text(None, "a lesson's summary", english) == ""
    assert texts(["Fil çıkar. ", "Kale"], "a quiz's answers", english) == (
        "The bishop comes out.",
        "Kale",
    )
    with pytest.raises(Unreadable, match="a lesson's name is not text"):
        text("  ", "a lesson's name", english)


def test_text_is_translated_when_the_table_has_it() -> None:
    assert app().translates("Çatal")
    assert not app().translates("Kale")


def test_the_app_s_own_phrases_must_be_in_the_table() -> None:
    found = app(phrases(TABLE))
    assert found.phrase(
        "Burada {fall} yerine {defense} oynarsa", fall="g6", defense="Nc6"
    ) == ("If they play Nc6 here instead of g6")
    with pytest.raises(
        ScriptError, match="has no English for 'Fikir'; the site has changed"
    ):
        found.phrase("Fikir")


def test_a_phrase_the_script_no_longer_says_fails_though_the_table_has_it() -> None:
    found = app(phrases({"Çatal": "Fork"}))
    assert found.phrase("Çatal") == "Fork"
    with pytest.raises(
        ScriptError, match="no longer says 'Taşların yerleri'; the site has changed"
    ):
        found.phrase("Taşların yerleri")


def test_a_phrase_said_only_inside_a_longer_string_is_not_said() -> None:
    found = app("Xe=[P(`Fikir ve plan`)]", table={"Fikir": "Idea"})
    with pytest.raises(ScriptError, match="no longer says 'Fikir'"):
        found.phrase("Fikir")


@pytest.mark.parametrize("quote", ['"', "'"])
def test_a_phrase_in_other_quotes_is_said(quote: str) -> None:
    found = app(f"Xe=[P({quote}Fikir{quote})]", table={"Fikir": "Idea"})
    assert found.phrase("Fikir") == "Idea"


@pytest.mark.parametrize(
    "english", ["{n, plural, one {# idea} other {# ideas}}", "{count} ideas"]
)
def test_a_phrase_whose_english_has_a_part_pgn_dl_does_not_fill_fails(
    english: str,
) -> None:
    found = app("Xe=[P(`{n} fikir`)]", table={"{n} fikir": english})
    with pytest.raises(ScriptError, match="has a part pgn-dl does not fill"):
        found.phrase("{n} fikir", n="2")


def test_a_value_is_found_by_its_shape_as_plain_data() -> None:
    found = app(
        "a1=[1,2]",
        "Ol=" + js([{"id": "tempo", "term": "Tempo", "steps": [{"move": "e4"}]}]),
    )
    assert found.find(ITEMS, "principles") == [
        {"id": "tempo", "term": "Tempo", "steps": [{"move": "e4"}]}
    ]


def test_no_value_of_the_shape_fails_naming_what_was_looked_for() -> None:
    with pytest.raises(ScriptError, match="the ZetaChess script has no principles"):
        app("a1=[1,2]").find(ITEMS, "principles")


def test_two_values_of_the_shape_fail_rather_than_pick_one() -> None:
    items = js([{"id": "tempo", "term": "Tempo"}])
    with pytest.raises(ScriptError, match="could be its principles"):
        app(f"Ol={items}", f"Bc={items}").find(ITEMS, "principles")


def test_a_name_is_resolved_by_the_shape_of_its_value() -> None:
    # Bc is a React object too; only the array of items has the shape.
    found = app("Bc=" + js([{"id": "legal", "term": "Légal"}]))
    assert found.declared("Bc", ITEMS, "traps") == [{"id": "legal", "term": "Légal"}]
    with pytest.raises(ScriptError, match="has no traps named 'Zz'"):
        found.declared("Zz", ITEMS, "traps")


def test_a_spread_is_the_value_of_that_name_with_the_same_shape() -> None:
    first = [{"id": "malzeme", "term": "Material"}]
    rest = [{"id": "tempo", "term": "Tempo"}]
    found = app(
        "Tl=" + js(rest),
        "Ol=" + Raw("[" + js(first)[1:-1] + ",...Tl]"),
        "uu={items:Ol,title:`Prensip sözlüğü`}",
    )
    assert found.declared("Ol", ITEMS, "principles") == first + rest


def test_of_values_spread_into_one_another_the_root_is_the_one_not_spread() -> None:
    found = app(
        'I2={"botvinnik-tal":' + js({"start": 3, "segments": []}) + "}",
        'R2={...I2,"tal-larsen":' + js({"start": 1, "segments": [{"ply": 0}]}) + "}",
    )
    assert found.root(SCRIPTS, "scripts") == {
        "botvinnik-tal": {"start": 3, "segments": []},
        "tal-larsen": {"start": 1, "segments": [{"ply": 0}]},
    }


def test_two_roots_fail_rather_than_pick_one() -> None:
    with pytest.raises(ScriptError, match="could be its scripts"):
        app(
            'I2={"a":' + js({"start": 3}) + "}", 'R2={"b":' + js({"start": 1}) + "}"
        ).root(SCRIPTS, "scripts")


def test_a_string_split_into_moves_is_the_list_it_makes() -> None:
    found = app("r4=[{id:`g`,term:`T`,moves:`e4.e5.Nf3`.split(`.`)}]")
    assert found.find(ITEMS, "games")[0]["moves"] == ["e4", "e5", "Nf3"]


@pytest.mark.parametrize(
    ("value", "message"),
    [
        (
            "{id:`a`,term:`T`,moves:f(1)}",
            "a value in the ZetaChess script's games is not data",
        ),
        (
            "{id:`a`,term:`T`,moves:Xe}",
            "a value in the ZetaChess script's games is not data",
        ),
        (
            "{id:`a`,term:`T`,moves:`${x}`}",
            "a value in the ZetaChess script's games is not data",
        ),
        (
            "{id:`a`,term:`T`,moves:`a`.split(1)}",
            "a value in the ZetaChess script's games is not data",
        ),
    ],
)
def test_a_value_that_is_not_data_fails(value: str, message: str) -> None:
    with pytest.raises(ScriptError, match=message):
        app(f"r4=[{value}]").find(ITEMS, "games")


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("Ol=", ".slice(0,1)"),
        ("Ol=", "||[]"),
        ("x=(Ol=", ").reverse()"),
        ("x={items:Ol=", "}.items.reverse()"),
    ],
)
def test_code_after_a_value_fails_as_it_may_change_the_value(
    before: str, after: str
) -> None:
    found = app(before + js([{"id": "tempo", "term": "Tempo"}]) + after)
    with pytest.raises(ScriptError, match="principles could not be read: code follows"):
        found.find(ITEMS, "principles")


def test_every_value_of_a_shape_is_listed_with_its_name() -> None:
    found = app(
        "Df=" + js([{"id": "a", "term": "A"}]), "Fv=" + js([{"id": "b", "term": "B"}])
    )
    assert found.every(ITEMS, "lessons") == [
        ("Df", [{"id": "a", "term": "A"}]),
        ("Fv", [{"id": "b", "term": "B"}]),
    ]


CONFIG = r"\{items:[\w$]+,groups:"
GROUPS = shape("[{id:@,name:@")
PHASES = shape("{nedir:@")
DICTIONARY = {"items": ITEMS, "groups": GROUPS, "title": STRING, "phaseNames": PHASES}


def dictionaries(traps: str = "Bc") -> App:
    return app(
        "Dl=" + js([{"id": "temel", "name": "Temel"}]),
        "El=" + js({"nedir": "Nedir?"}),
        "Tl=" + js([{"id": "tempo", "term": "Tempo"}]),
        "Ol=" + Raw("[" + js([{"id": "malzeme", "term": "Malzeme"}])[1:-1] + ",...Tl]"),
        "uu={items:Ol,groups:Dl,title:`Prensip sözlüğü`,phaseNames:El,seenKey:tu}",
        "Bc=" + js([{"id": "legal", "term": "Légal"}]),
        f"t4={{items:{traps},groups:"
        + js([{"id": "temel", "name": "İlk tuzaklar"}])
        + ",title:`Tuzaklar sözlüğü`,phaseNames:"
        + js({"nedir": "Tuzak"})
        + ",practice:!0,open:e=>e.id}",
    )


def test_an_object_s_fields_are_read_whether_they_name_their_values_or_write_them() -> (
    None
):
    found = dictionaries()
    # Fields not asked for are passed over unread, code and names alike.
    assert found.object(CONFIG, "dictionary", DICTIONARY, title="Prensip sözlüğü") == {
        "items": [
            {"id": "malzeme", "term": "Malzeme"},
            {"id": "tempo", "term": "Tempo"},
        ],
        "groups": [{"id": "temel", "name": "Temel"}],
        "title": "Prensip sözlüğü",
        "phaseNames": {"nedir": "Nedir?"},
    }
    assert found.object(CONFIG, "dictionary", DICTIONARY, title="Tuzaklar sözlüğü") == {
        "items": [{"id": "legal", "term": "Légal"}],
        "groups": [{"id": "temel", "name": "İlk tuzaklar"}],
        "title": "Tuzaklar sözlüğü",
        "phaseNames": {"nedir": "Tuzak"},
    }


def test_an_object_is_picked_before_the_rest_of_it_is_read() -> None:
    # The traps' items name nothing in the script: only reading them fails.
    found = dictionaries(traps="Xx")
    picked = found.object(CONFIG, "dictionary", DICTIONARY, title="Prensip sözlüğü")
    assert picked["title"] == "Prensip sözlüğü"
    with pytest.raises(ScriptError, match="has no dictionary's items named 'Xx'"):
        found.object(CONFIG, "dictionary", DICTIONARY, title="Tuzaklar sözlüğü")


def test_no_object_or_two_with_those_fields_fail() -> None:
    with pytest.raises(ScriptError, match="the ZetaChess script has no dictionary"):
        dictionaries().object(CONFIG, "dictionary", DICTIONARY, title="Sözlük")
    twice = app(
        "Ol=" + js([{"id": "tempo", "term": "Tempo"}]),
        "uu={items:Ol,groups:Ol,title:`Sözlük`}",
        "t4={items:Ol,groups:Ol,title:`Sözlük`}",
    )
    with pytest.raises(ScriptError, match="could be its dictionary"):
        twice.object(CONFIG, "dictionary", DICTIONARY, title="Sözlük")


@pytest.mark.parametrize(
    ("groups", "message"),
    [
        ("Dl", "has no dictionary's groups named 'Dl'"),
        ("[...Zz]", "has no dictionary's groups named 'Zz'"),
        ("f(1)", "script's dictionary's groups is not data: Call"),
        ("[...f()]", "script's dictionary's groups is not data: a spread"),
        ("{...Gl}", "spreads into its dictionary's groups a value of another kind"),
        (
            "[{id:`temel`,name:`Temel`}].slice(1)",
            "dictionary's groups could not be read: code follows",
        ),
    ],
)
def test_a_field_that_cannot_be_read_fails_naming_the_field(
    groups: str, message: str
) -> None:
    found = app(
        "Ol=" + js([{"id": "tempo", "term": "Tempo"}]),
        "Gl=" + js([{"id": "temel", "name": "Temel"}]),
        f"uu={{items:Ol,groups:{groups},title:`Sözlük`}}",
    )
    with pytest.raises(ScriptError, match=message):
        found.object(CONFIG, "dictionary", DICTIONARY, title="Sözlük")


@pytest.mark.parametrize(
    ("other", "message"),
    [
        ("title:P(`Tuzaklar`)", "dictionary candidate t4's title is not data"),
        ("title:`Tuzaklar`,open(e){}", "dictionary candidate t4 could not be read"),
    ],
)
def test_an_error_in_an_object_not_yet_picked_names_that_object(
    other: str, message: str
) -> None:
    found = app(
        "Ol=" + js([{"id": "tempo", "term": "Tempo"}]),
        "Dl=" + js([{"id": "temel", "name": "Temel"}]),
        "uu={items:Ol,groups:Dl,title:`Sözlük`}",
        f"t4={{items:Ol,groups:Dl,{other}}}",
    )
    with pytest.raises(ScriptError, match=message):
        found.object(CONFIG, "dictionary", DICTIONARY, title="Sözlük")


def test_code_after_an_object_fails_only_when_that_object_is_picked() -> None:
    found = app(
        "Ol=" + js([{"id": "tempo", "term": "Tempo"}]),
        "Dl=" + js([{"id": "temel", "name": "Temel"}]),
        "uu={items:Ol,groups:Dl,title:`Sözlük`}",
        "t4={items:Ol,groups:Dl,title:`Tuzaklar`}.items",
    )
    picked = found.object(CONFIG, "dictionary", DICTIONARY, title="Sözlük")
    assert picked["title"] == "Sözlük"
    with pytest.raises(ScriptError, match="dictionary could not be read: code follows"):
        found.object(CONFIG, "dictionary", DICTIONARY, title="Tuzaklar")


@pytest.mark.parametrize(
    "traps",
    [
        "t4={items:Ol,groups:Dl,title:`Tuzaklar`,...Xl}",
        "t4={items:Ol,groups:Dl,...Xl,title:`Tuzaklar`}",
        "t4={items:Ol,groups:Dl,...Xl}",
        "t4={items:Ol,groups:Dl,title:`Tuzaklar`,...Yl()}",
    ],
)
@pytest.mark.parametrize("title", ["Sözlük", "Tuzaklar"])
def test_a_spread_into_any_object_of_the_shape_makes_every_lookup_fail(
    traps: str, title: str
) -> None:
    # Lookups do not work out which of t4's fields come from the spread.
    found = app(
        "Ol=" + js([{"id": "tempo", "term": "Tempo"}]),
        "Dl=" + js([{"id": "temel", "name": "Temel"}]),
        "Xl={practice:!0}",
        "Yl=()=>Xl",
        "uu={items:Ol,groups:Dl,title:`Sözlük`}",
        traps,
        "p2={items:Ol,groups:Dl,title:`Prensipler`}",
    )
    with pytest.raises(ScriptError, match="dictionary candidate t4 has a spread"):
        found.object(CONFIG, "dictionary", {"title": STRING}, title=title)
