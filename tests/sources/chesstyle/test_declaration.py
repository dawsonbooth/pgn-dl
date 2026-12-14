"""chesstyle.net's source declaration."""

from __future__ import annotations

import pytest

from pgn_dl.core.extractor import WholeSection
from pgn_dl.core.registry import UnknownSource, has_login, resolve_url
from pgn_dl.sources import chesstyle


def test_the_declaration_names_the_site_and_has_no_login() -> None:
    assert chesstyle.declaration.label == "chesstyle.net"
    assert chesstyle.declaration.login is None
    assert not has_login("chesstyle")


def test_every_extractor_is_declared() -> None:
    kinds = [e.extractor.kind for e in chesstyle.declaration.extractors]
    assert kinds == ["curriculum", "opening-courses", "concepts"]


def test_the_help_says_no_login_is_needed() -> None:
    # Words, not sentences: the help is prose that gets reflowed.
    for entry in chesstyle.declaration.extractors:
        assert "No login" in entry.help, entry.extractor.kind


def test_each_kind_owns_its_urls() -> None:
    owners = {
        "https://chesstyle.net/learn/lessons?lesson=knight-forks": (
            "chesstyle:curriculum"
        ),
        "https://www.chesstyle.net/learn/openings/course/italian-game-basics": (
            "chesstyle:opening-courses"
        ),
        "https://chesstyle.net/learn/concept/knight-fork/": "chesstyle:concepts",
    }
    for url, key in owners.items():
        assert resolve_url(url).key == key, url


@pytest.mark.parametrize(
    "url",
    [
        "https://chesstyle.net/learn/openings",
        "https://chesstyle.net/learn/library",
        "https://chesstyle.net/learn/openings/studio",
        "https://chesstyle.net/learn",
    ],
)
def test_a_listing_or_a_page_of_another_kind_is_not_a_collection(url: str) -> None:
    with pytest.raises(UnknownSource):
        resolve_url(url)


def test_a_stage_of_the_curriculum_is_refused() -> None:
    with pytest.raises(WholeSection, match="is a stage of the curriculum"):
        resolve_url("https://chesstyle.net/learn/lessons?stage=master")
