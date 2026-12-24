"""ignitechess.com's source declaration."""

from __future__ import annotations

import pytest

from pgn_dl.core.registry import UnknownSource, has_login, resolve_url
from pgn_dl.sources import ignitechess

from .conftest import ROOT


def test_the_declaration_names_the_site_and_has_no_login() -> None:
    assert ignitechess.declaration.label == "ignitechess.com"
    assert ignitechess.declaration.login is None
    assert not has_login("ignitechess")


def test_every_extractor_is_declared() -> None:
    kinds = [e.extractor.kind for e in ignitechess.declaration.extractors]
    assert kinds == ["endgame-course", "endgame-drills"]


def test_the_help_says_no_login_is_needed() -> None:
    # Words, not sentences: the help is prose that gets reflowed.
    for entry in ignitechess.declaration.extractors:
        assert "No login" in entry.help, entry.extractor.kind


@pytest.mark.parametrize("path", ["endgames", "endgame-practice"])
def test_the_site_s_other_pages_are_not_collections(path: str) -> None:
    with pytest.raises(UnknownSource):
        resolve_url(f"{ROOT}/{path}")
