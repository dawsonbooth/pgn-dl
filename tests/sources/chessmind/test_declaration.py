"""chessmind.ai's source declaration."""

from __future__ import annotations

import pytest

from pgn_dl.core.registry import UnknownSource, resolve_url
from pgn_dl.sources import chessmind
from pgn_dl.sources.chessmind.auth import login

from .conftest import SITE


def test_the_declaration_names_the_site_and_login() -> None:
    assert chessmind.declaration.label == "chessmind.ai"
    assert chessmind.declaration.login is login


def test_every_extractor_is_declared() -> None:
    kinds = [e.extractor.kind for e in chessmind.declaration.extractors]
    assert kinds == ["opening-courses", "positional-puzzles", "endgame-training"]


def test_every_help_names_the_login_command() -> None:
    for entry in chessmind.declaration.extractors:
        assert "`pgn-dl login chessmind`" in entry.help, entry.extractor.kind


def test_each_kind_owns_its_urls() -> None:
    owners = {
        "es/openings/italian-game": "chessmind:opening-courses",
        "positional-puzzles/2v8oysqf": "chessmind:positional-puzzles",
        "endgame-training/lucena": "chessmind:endgame-training",
    }
    for path, key in owners.items():
        assert resolve_url(f"{SITE}/{path}").key == key, path


@pytest.mark.parametrize(
    "path",
    [
        "middlegame-training/unnamed-1",
        "endgames/lucena-position",
        "openings-explorer/italian-game",
        "",
    ],
)
def test_a_page_outside_the_three_sections_has_no_command(path: str) -> None:
    with pytest.raises(UnknownSource):
        resolve_url(f"{SITE}/{path}")
