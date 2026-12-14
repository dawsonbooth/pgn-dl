"""Narrated games: a famous game with the app's narration after the moves it
speaks at."""

from __future__ import annotations

import pytest

from pgn_dl.core.models import Collection, ItemRef
from pgn_dl.sources.zetachess.bundle import App
from pgn_dl.sources.zetachess.narrated_games import NarratedGamesExtractor, read_games
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import FREE_MEMBER, ROOT, Raw, SiteFetcher, entry_script, games, js, site

COLLECTION = Collection(
    "zetachess", "narrated-games", "narrated-games", "Narrated games"
)

TITLE = "Tal – Larsen (Ünlü oyun), Adaylar maçı, Bled 1965"
TABLE = {
    TITLE: "Tal – Larsen (A famous game), Candidates match, Bled 1965",
    "İtalyan Oyunu": "Italian Game",
    "Oyundan önce.": "Before the game.",
    "Fil çıkar.": "The bishop comes out.",
    "f7'ye bakar.": "It eyes f7.",
    "Merkez açılır!": "The centre opens!",
}
MOVES = "e4.e5.Nf3.Nc6.Bc4.Bc5.c3.Nf6.d4.exd4.cxd4.Bb4+"
SEGMENTS = [
    {"ply": -1, "text": "Oyundan önce."},
    {"ply": 4, "text": "Fil çıkar.", "arrows": [["c4", "f7", "bad"]]},
    {"ply": 4, "text": "f7'ye bakar.", "arrows": [["f1", "c4", "good"]]},
    {
        "ply": 8,
        "brilliant": True,
        "text": "Merkez açılır!",
        "arrows": [["d4", "e5", "good"]],
    },
]


def story(
    id: str = "tal-larsen", title: str = TITLE, moves: str = MOVES, **fields: object
) -> str:
    """A story as the build writes it, its moves one string split."""
    rest = {
        "evals": [20, 30],
        "opening": {"name": "Italian Game: Classical Variation", "tr": "İtalyan Oyunu"},
        "openingPly": 6,
        "swings": [{"ply": 8, "move": "d4", "best": "d3", "before": 30, "after": 10}],
        "intro": "Giriş.",
        "outro": "Son.",
        "notes": [{"ply": 8, "text": "Not.", "brilliant": True}],
        **fields,
    }
    return (
        f"{{id:{js(id)},title:{js(title)},moves:{js(moves)}.split(`.`),"
        + js(rest)[1:-1]
        + "}"
    )


def declarations(stories: list[str], scripts: dict[str, list[dict]]) -> list[str]:
    spread = {
        key: {"start": 4, "moveMs": 450, "segments": value}
        for key, value in scripts.items()
    }
    return [
        "r4=" + Raw("[" + ",".join(stories) + "]"),
        "I2=" + js({"eski": {"start": 1, "moveMs": 450, "segments": []}}),
        "R2=" + Raw("{...I2," + js(spread)[1:-1] + "}"),
    ]


def app(
    stories: list[str], scripts: dict[str, list[dict]], table: dict[str, str] = TABLE
) -> App:
    return App(entry_script(*declarations(stories, scripts)), table)


def written(found: App) -> list:
    [item] = [item for item in read_games(found) if item.id == "tal-larsen"]
    return games(item.pgn(COLLECTION))


def test_the_games_are_listed_in_order_with_their_english_titles() -> None:
    found = read_games(app([story(), story("eski", "Eski")], {"tal-larsen": SEGMENTS}))
    assert [(g.id, g.name) for g in found] == [
        ("tal-larsen", "Tal – Larsen (A famous game), Candidates match, Bled 1965"),
        ("eski", "Eski"),
    ]


def test_the_game_s_headers_come_from_its_title_and_opening() -> None:
    [game] = written(app([story()], {"tal-larsen": SEGMENTS}))
    assert dict(game.headers) == {
        "Event": "Tal – Larsen (A famous game), Candidates match, Bled 1965",
        "Site": "zetachess.com",
        "Date": "1965.??.??",
        "Round": "?",
        "White": "Tal",
        "Black": "Larsen",
        "Result": "*",
        "Opening": "Italian Game",
        "ZetaChessGameId": "tal-larsen",
    }


def test_an_opening_without_english_is_named_as_the_story_names_it() -> None:
    table = {k: v for k, v in TABLE.items() if k != "İtalyan Oyunu"}
    [game] = written(app([story()], {"tal-larsen": SEGMENTS}, table))
    assert game.headers["Opening"] == "Italian Game: Classical Variation"


def test_the_narration_follows_the_moves_it_speaks_at() -> None:
    [game] = written(app([story()], {"tal-larsen": SEGMENTS}))
    assert [m.san() for m in game.mainline()][-1] == "Bb4+"
    assert game.comment == "Before the game."
    moves = list(game.mainline())
    # Two segments at one move are one comment; the arrows are the first's.
    assert moves[4].comment == "The bishop comes out. It eyes f7. [%cal Rc4f7]"
    assert moves[8].comment == "The centre opens! [%cal Gd4e5]"
    # A brilliant move is marked as the app marks it, with !!.
    assert moves[8].nags == {3}
    assert not moves[4].nags


def test_a_game_without_narration_in_english_fails() -> None:
    # The app tells it from notes and engine figures instead.
    table = {k: v for k, v in TABLE.items() if k != "Merkez açılır!"}
    with pytest.raises(
        Unreadable, match="ZetaChess game 'tal-larsen' has no narration in English"
    ):
        written(app([story()], {"tal-larsen": SEGMENTS}, table))
    with pytest.raises(
        Unreadable, match="ZetaChess game 'tal-larsen' has no narration in English"
    ):
        written(app([story()], {}))


@pytest.mark.parametrize(
    ("segments", "message"),
    [
        (
            [{"ply": 12, "text": "Oyundan önce."}],
            "speaks at ply 12, past its last move",
        ),
        ([{"ply": "4", "text": "Oyundan önce."}], "is not a whole number"),
        (
            [{"ply": -2, "text": "Oyundan önce."}],
            "speaks at ply -2, before the game",
        ),
        (
            [{"ply": 4, "text": "Fil çıkar.", "arrows": [["c4", "f7"]]}],
            "segment 1's arrows are not",
        ),
        (
            [{"ply": 4, "text": "Fil çıkar.", "arrows": [["c4", "f7", "mor"]]}],
            "draws an arrow in a tone pgn-dl does not know: 'mor'",
        ),
    ],
)
def test_a_narration_in_another_shape_fails(segments: list[dict], message: str) -> None:
    with pytest.raises(Unreadable, match=message):
        written(app([story()], {"tal-larsen": segments}))


def test_a_narration_without_its_segments_fails() -> None:
    found = App(
        entry_script(
            "r4=" + Raw("[" + story() + "]"),
            "R2=" + js({"tal-larsen": {"start": 4, "moveMs": 450, "parts": SEGMENTS}}),
        ),
        TABLE,
    )
    with pytest.raises(Unreadable, match="narration segments are missing"):
        written(found)


def test_narration_is_looked_up_as_it_is_written() -> None:
    # The app looks text up whole, spaces and all.
    table = TABLE | {"Fil çıkar. ": "The bishop comes out."}
    segments = [{"ply": 4, "text": "Fil çıkar. "}]
    [game] = written(app([story()], {"tal-larsen": segments}, table))
    assert list(game.mainline())[4].comment == "The bishop comes out."


def test_a_different_game_in_another_shape_does_not_stop_this_one() -> None:
    found = app(
        [story("bozuk", "Bozuk", moves="e4.Ke3"), story()],
        {"bozuk": SEGMENTS[:1], "tal-larsen": SEGMENTS},
    )
    bad, good = read_games(found)
    assert games(good.pgn(COLLECTION))
    with pytest.raises(Unreadable, match="'bozuk' plays 'Ke3', illegal"):
        bad.pgn(COLLECTION)


def test_a_move_that_cannot_be_played_fails() -> None:
    with pytest.raises(
        Unreadable, match="ZetaChess game 'tal-larsen' plays 'Ke3', illegal"
    ):
        written(app([story(moves="e4.Ke3")], {"tal-larsen": SEGMENTS[:1]}))


@pytest.mark.usefixtures("signed_in")
async def test_a_game_is_downloaded_by_its_id_without_premium() -> None:
    pages = site(
        declarations([story(), story("eski", "Eski")], {"tal-larsen": SEGMENTS}), TABLE
    ) | {f"{ROOT}/api/me": FREE_MEMBER}
    fetcher = SiteFetcher(pages)
    extractor = NarratedGamesExtractor("tal-larsen")
    collection, refs = await extractor.discover(fetcher)
    assert (collection.slug, collection.name) == ("narrated-games", "Narrated games")
    assert refs == [
        ItemRef(
            "tal-larsen", ("01-tal-larsen-a-famous-game-candidates-match-bled-1965",)
        )
    ]
    item = await extractor.fetch(fetcher, refs[0])
    [game] = games(item.pgn)
    assert game.headers["ZetaChessGameId"] == "tal-larsen"


@pytest.mark.usefixtures("signed_in")
async def test_a_game_without_english_narration_fails_when_fetched() -> None:
    # It is listed, so it keeps its number, and fails on its own.
    fetcher = SiteFetcher(
        site(declarations([story(), story("yeni", "Yeni")], {}), TABLE)
    )
    extractor = NarratedGamesExtractor("yeni")
    _, refs = await extractor.discover(fetcher)
    assert refs == [ItemRef("yeni", ("02-yeni",))]
    with pytest.raises(Unreadable, match="no narration in English"):
        await extractor.fetch(fetcher, refs[0])
