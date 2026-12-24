"""Fakes for the ChessMind tests.

The API's answers are invented in the live shape, never captured. Nothing here
reaches the network.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

import pytest

from pgn_dl.core.fetch import FetchError

API = "https://api.chessmind.ai/api"
SITE = "https://chessmind.ai"


@pytest.fixture(autouse=True)
def _visitor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A profile of its own for every test, with nothing saved in it."""
    monkeypatch.setenv("PGN_DL_PROFILE", str(tmp_path))


class ApiFetcher:
    """Answers the API's URLs from ``answers``, recording each request."""

    def __init__(self, answers: Mapping[str, object]) -> None:
        self.answers = {f"{API}/{path}": answer for path, answer in answers.items()}
        self.requests: list[tuple[str, dict[str, str]]] = []

    async def get_text(self, url: str, *, headers: Mapping[str, str]) -> str:
        self.requests.append((url, dict(headers)))
        if url not in self.answers:
            raise FetchError(f"{url} failed: 404 (JSON body)", status=404)
        answer = self.answers[url]
        return answer if isinstance(answer, str) else json.dumps(answer)

    async def post_text(self, url, *, headers, body):  # pragma: no cover
        raise AssertionError("the API is only read")

    async def post_json(self, url, *, headers, json):  # pragma: no cover
        raise AssertionError("the API is only read")


def markup(english: str, spanish: str = "En español") -> str:
    """Text as the site writes it, in English and Spanish."""
    return f'<div class = "comment"><EN>{english}</EN> <ES>{spanish}</ES></div>'


def move(printed: str, comment: str | None = None, **fields: object) -> dict:
    """A move as the site prints it, with its comment, if any."""
    said = {} if comment is None else {"comment": markup(comment)}
    return {"printable_move": printed, **said, **fields}
