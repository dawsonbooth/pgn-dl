"""Finding a content chunk: the page names the entry script, which lists the chunks."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import FetchError
from pgn_dl.sources.chesstyle.bundle import find_chunk

from .conftest import ENTRY, PAGE, ROOT, SiteFetcher, chunk_url, entry_script, site

CHUNK = 'const a=[{id:"knight-fork",conceptIds:["fork"]}];export{a as L};'


async def test_the_chunk_is_found_through_the_page_and_the_entry_script() -> None:
    fetcher = SiteFetcher(site("learnConcepts", CHUNK))
    assert await find_chunk(fetcher, "learnConcepts", "conceptIds:[") == CHUNK
    assert fetcher.urls == [PAGE, ROOT + ENTRY, chunk_url("learnConcepts")]
    # The site is public: no request sends a session.
    assert all(headers == {} for _, headers in fetcher.requests)


async def test_a_chunk_of_the_name_without_the_marker_is_passed_over() -> None:
    pages = site("index", CHUNK) | {
        ROOT + ENTRY: entry_script(
            "assets/index-OTHER001.js", "assets/index-CHUNK001.js"
        ),
        chunk_url("index", "OTHER001"): "const e=1;export{e as a};",
    }
    fetcher = SiteFetcher(pages)
    assert await find_chunk(fetcher, "index", "conceptIds:[") == CHUNK
    assert fetcher.urls[2:] == [chunk_url("index", "OTHER001"), chunk_url("index")]


async def test_the_entry_script_is_not_read_again_as_a_chunk_of_its_name() -> None:
    entry = entry_script("assets/index-ENTRY001.js", "assets/index-CHUNK001.js")
    fetcher = SiteFetcher(site("index", CHUNK) | {ROOT + ENTRY: entry})
    assert await find_chunk(fetcher, "index", "conceptIds:[") == CHUNK
    assert fetcher.urls == [PAGE, ROOT + ENTRY, chunk_url("index")]


async def test_a_page_naming_no_entry_script_fails() -> None:
    pages = site("learnConcepts", CHUNK) | {PAGE: "<!doctype html><html></html>"}
    with pytest.raises(FetchError, match="found no entry script on chesstyle.net"):
        await find_chunk(SiteFetcher(pages), "learnConcepts", "conceptIds:[")


@pytest.mark.parametrize(("stem", "marker"), [("learnConcepts", "nowhere"), ("x", "a")])
async def test_no_chunk_of_the_name_with_the_marker_fails(
    stem: str, marker: str
) -> None:
    with pytest.raises(
        FetchError, match=f"no chesstyle.net chunk named '{stem}' contains"
    ):
        await find_chunk(SiteFetcher(site("learnConcepts", CHUNK)), stem, marker)
