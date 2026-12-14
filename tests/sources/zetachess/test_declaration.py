"""zetachess.com's source declaration."""

from __future__ import annotations

import pytest

from pgn_dl.core.registry import UnknownSource, resolve_url
from pgn_dl.sources import zetachess
from pgn_dl.sources.zetachess.auth import login
from pgn_dl.sources.zetachess.section import SectionExtractor

KINDS = [
    "start-chess",
    "middlegame",
    "endgame",
    "advanced-tactics",
    "brilliant-moves",
    "principle-lessons",
    "principles",
    "traps",
    "narrated-games",
]


def test_the_declaration_names_the_site_and_login() -> None:
    assert zetachess.declaration.label == "zetachess.com"
    assert zetachess.declaration.login is login


def test_every_extractor_is_declared_in_the_app_s_order() -> None:
    assert [e.extractor.kind for e in zetachess.declaration.extractors] == KINDS


def test_the_help_says_every_kind_needs_a_login_and_names_its_plans() -> None:
    plans = {
        "middlegame": ("Premium",),
        "endgame": ("Premium",),
        "advanced-tactics": ("Premium",),
        "brilliant-moves": ("Premium", "Ad-free"),
        "principle-lessons": ("Premium",),
    }
    # Words, not sentences: the help is prose that gets reflowed.
    for declared in zetachess.declaration.extractors:
        extractor, help = declared.extractor, declared.help
        assert issubclass(extractor, SectionExtractor)
        kind = extractor.kind
        assert "`pgn-dl login zetachess`" in help, kind
        assert extractor.plans == plans.get(kind, ()), kind
        if kind in plans:
            assert f"with {' or '.join(plans[kind])}" in help, kind
        else:
            assert "Premium" not in help and "Ad-free" not in help, kind


def test_no_url_reaches_zetachess() -> None:
    with pytest.raises(UnknownSource):
        resolve_url("https://zetachess.com/")
