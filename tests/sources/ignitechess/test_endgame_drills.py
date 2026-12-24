"""The Endgame Drills: targets, categories in order, one file per category."""

from __future__ import annotations

import json
from typing import Any

import chess.pgn
import pytest

from pgn_dl.core import registry
from pgn_dl.core.extractor import WholeSection
from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.sources.ignitechess.endgame_drills import (
    EndgameDrillsExtractor,
    category_from,
)

from .conftest import ROOT, SiteFetcher, games, page

DRILLS = f"{ROOT}/endgames/drills"
QUEENS = f"{DRILLS}/queen-endgames"

SHELTER = "8/8/8/8/3Q4/1K6/P7/6qk w - - 0 1"
CHECKS = "8/8/8/8/3Q4/1K6/P7/6qk b - - 0 1"
SEVENTH = "8/2kP4/8/8/8/8/8/K6Q w - - 0 1"

GUIDE = (
    '<section class="card" aria-labelledby="category-study-guide"><div>'
    '<h2 id="category-study-guide" class="title">Keep the queen central</h2>'
    '<p class="mt-3">It <a href="/queen">checks</a> from every side.</p>'
    '<h2 class="mt-6">What to focus on</h2>'
    "<ul><li>Don&#x27;t rush.</li><li>Count the checks.</li></ul>"
    '<p class="mt-5">Learn more in the <a href="/endgame-course">course</a>.</p>'
    "</div></section>"
)


def drill(fen: str, target: str = "checkmate") -> dict[str, Any]:
    # drillNumber is not always the drill's place in its section.
    return {"id": "d-1", "fen": fen, "target": target, "drillNumber": 7, "rating": 900}


CATEGORY = {
    "title": "Queen Endgames",
    "slug": "queen-endgames",
    "shortDescription": "Steer the queen.",
    "sections": [
        {
            "title": "Queen and Pawn",
            "shortDescription": "Hide from the checks.",
            "drills": [drill(SHELTER), drill(CHECKS, "draw")],
        },
        {
            "title": "Queen against King",
            "shortDescription": "",
            "drills": [drill(SEVENTH)],
        },
    ],
}


def listing(*slugs: str) -> str:
    return page(
        *(
            f'<a class="open" href="/endgames/drills/{s}">Open category</a>'
            for s in slugs
        )
    )


def category_page(guide: str = GUIDE) -> str:
    return page(
        '<script type="application/json" id="endgame-drill-public-data">'
        f"{json.dumps(CATEGORY)}</script>",
        guide,
    )


@pytest.mark.parametrize(
    "target",
    [
        QUEENS,
        "https://www.ignitechess.com/el/endgames/drills/Queen-Endgames/?ref=blog",
        f"{QUEENS}/play/d-1",
        " queen-endgames ",
    ],
)
def test_targets(target: str) -> None:
    assert category_from(target) == "queen-endgames"


def test_the_drills_page_is_refused() -> None:
    with pytest.raises(WholeSection, match="is all of the Endgame Drills; give one"):
        registry.resolve_url(DRILLS)


@pytest.mark.parametrize(
    "target", ["", f"{ROOT}/endgames", f"{QUEENS}/edit", "https://example.com/x"]
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(ValueError, match="could not read an IgniteChess drill"):
        category_from(target)


async def test_a_category_keeps_its_number_in_the_site_s_order() -> None:
    # A category linked twice counts once.
    slugs = ("rook-endgames", "rook-endgames", "queen-endgames")
    fetcher = SiteFetcher({DRILLS: listing(*slugs)})
    extractor = registry.resolve_url(QUEENS)
    assert isinstance(extractor, EndgameDrillsExtractor)
    collection, refs = await extractor.discover(fetcher)
    assert (collection.kind, collection.slug) == ("endgame-drills", "endgame-drills")
    assert collection.name == "Endgame Drills"
    assert [ref.path for ref in refs] == [("02-queen-endgames",)]
    assert fetcher.urls == [DRILLS]


async def test_a_category_the_site_does_not_have_is_refused() -> None:
    with pytest.raises(UnknownTarget, match="no drill category 'queen-endgames'"):
        await EndgameDrillsExtractor("queen-endgames").discover(
            SiteFetcher({DRILLS: listing("basic-mates")})
        )


async def test_a_listing_without_categories_means_the_site_changed() -> None:
    with pytest.raises(FetchError, match="the site has changed") as refused:
        await EndgameDrillsExtractor("queen-endgames").discover(
            SiteFetcher({DRILLS: listing()})
        )
    assert not isinstance(refused.value, UnknownTarget)


async def read_category(html: str) -> list[chess.pgn.Game]:
    fetcher = SiteFetcher({DRILLS: listing("queen-endgames"), QUEENS: html})
    extractor = EndgameDrillsExtractor("queen-endgames")
    _, [ref] = await extractor.discover(fetcher)
    item = await extractor.fetch(fetcher, ref)
    assert fetcher.urls == [DRILLS, QUEENS]
    assert item.pgn is not None
    return games(item.pgn)


async def test_each_drill_is_a_game_numbered_in_its_section() -> None:
    found = [game.headers for game in await read_category(category_page())]
    assert [h["FEN"] for h in found] == [SHELTER, CHECKS, SEVENTH]
    assert [h["Round"] for h in found] == ["1.1", "1.2", "2.1"]
    assert [(h["White"], h["Black"]) for h in found] == [
        ("Queen and Pawn", "?"),
        ("?", "Queen and Pawn"),
        ("Queen against King", "?"),
    ]
    for headers in found:
        assert headers["Event"] == "Queen Endgames"
        assert headers["Site"] == "ignitechess.com"
        assert headers["IgniteChessSlug"] == "queen-endgames"


async def test_the_first_drill_has_the_guide_and_its_section_s_description() -> None:
    first, second, third = await read_category(category_page())
    assert first.comment.split("\n\n") == [
        "Steer the queen.",
        "Keep the queen central",
        "It checks from every side.",
        "What to focus on",
        "- Don't rush.\n- Count the checks.",
        "Learn more in the course.",
        "Queen and Pawn",
        "Hide from the checks.",
        "Objective: Win.",
    ]
    assert second.comment == "Hold the draw."
    # A section without a description adds no text.
    assert third.comment == "Objective: Win."


async def test_a_category_page_without_its_guide_fails() -> None:
    with pytest.raises(FetchError, match="found no guide on .*queen-endgames"):
        await read_category(category_page(guide=""))
