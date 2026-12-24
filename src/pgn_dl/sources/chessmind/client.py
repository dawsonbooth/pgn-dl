"""Client for ChessMind's API, under https://api.chessmind.ai/api/.

Every request sends the saved token, if there is one, as the web app does.
"""

from __future__ import annotations

import json
from typing import Any

from ...core.fetch import Fetcher, FetchError, UnknownTarget

BASE = "https://api.chessmind.ai/api"


class Client:
    """One run's view of the site: the saved account's, or a visitor's."""

    def __init__(self, fetcher: Fetcher, *, token: str | None) -> None:
        self._fetcher = fetcher
        self._headers = {"Accept": "application/json"}
        if token is not None:
            self._headers["Authorization"] = token

    async def course(self, slug: str) -> dict[str, Any]:
        """An opening course, with its lines."""
        return await self._item("opening course", slug, f"simple_books/{slug}/")

    async def puzzles(self) -> dict[str, Any]:
        """The positional puzzles, as many as this viewer is served."""
        return await self._get_json("positional-puzzles/")

    async def lesson(self, slug: str) -> dict[str, Any]:
        """One endgame lesson, by the request the app sends to open it."""
        path = f"endgame-training/lessons/{slug}/?lang=en"
        return await self._item("endgame lesson", slug, path)

    def locked(self, subject: str) -> str:
        """The message that ``subject`` is locked, with how to sign in.

        With a token it gives two reasons, because the API does not say when it
        has refused a token (see ``auth.py``).
        """
        if "Authorization" in self._headers:
            return (
                f"{subject} is locked: this account does not have it, or its "
                "session has expired; run: pgn-dl login chessmind"
            )
        return (
            f"{subject} is locked for visitors; run: pgn-dl login chessmind, "
            "if your account has it"
        )

    async def _item(self, noun: str, slug: str, path: str) -> dict[str, Any]:
        """The ``noun`` at ``path``, where a 404 means the site has no ``slug``."""
        try:
            return await self._get_json(path)
        except FetchError as exc:
            if exc.status != 404:
                raise
            raise UnknownTarget(f"ChessMind has no {noun} {slug!r}") from None

    async def _get_json(self, path: str) -> dict[str, Any]:
        url = f"{BASE}/{path}"
        body = await self._fetcher.get_text(url, headers=self._headers)
        try:
            data = json.loads(body)
        except ValueError:
            # The body is left out: it may be a sign-in page, and the request
            # may have included the token.
            raise FetchError(f"{url}: response body is not JSON") from None
        if not isinstance(data, dict):
            raise FetchError(f"{url}: response is not a JSON object")
        return data
