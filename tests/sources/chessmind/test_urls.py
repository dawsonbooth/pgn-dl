"""The opening course a target names, by its URL, with a language prefix or
without one, or by its slug."""

from __future__ import annotations

import pytest

from pgn_dl.core.extractor import WholeSection
from pgn_dl.sources.chessmind.urls import slug_from

from .conftest import SITE


@pytest.mark.parametrize(
    "target",
    [
        f"{SITE}/openings/italian-game",
        f"{SITE}/openings/italian-game/learn#3",
        f"{SITE}/openings/italian-game/model-games",
        "https://www.chessmind.ai/es/openings/italian-game/?utm_source=x#top",
        "italian-game",
        " Italian-Game ",
    ],
)
def test_a_url_or_a_slug_names_a_course(target: str) -> None:
    assert slug_from(target, "openings", "opening course") == "italian-game"


@pytest.mark.parametrize(
    "target", [f"{SITE}/openings", f"{SITE}/es/openings/?sort=new", "all"]
)
def test_a_whole_section_is_refused_with_what_to_give(target: str) -> None:
    with pytest.raises(WholeSection, match="give one opening course's URL or slug"):
        slug_from(target, "openings", "opening course")


@pytest.mark.parametrize(
    "target",
    [
        "",
        "two words",
        f"{SITE}/endgames/lucena",
        "https://example.com/openings/italian-game",
        # A course's page in a mode that does not show its lines.
        f"{SITE}/openings/italian-game/puzzles",
        f"{SITE}/openings/italian-game/video",
    ],
)
def test_other_targets_are_refused(target: str) -> None:
    with pytest.raises(ValueError, match="could not read a ChessMind opening course"):
        slug_from(target, "openings", "opening course")
