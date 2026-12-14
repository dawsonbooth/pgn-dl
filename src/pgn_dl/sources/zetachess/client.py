"""Client for ZetaChess's API, under https://zetachess.com/api/.

Requests carry the saved session cookie, and ``zc_lang=en``: the API answers
in Turkish without it, whatever else the request says. Signed out, the API
answers every call with 401 and an empty body.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from ...core.fetch import Fetcher, FetchError
from .auth import ROOT
from .values import obj, objects, text

BASE = f"{ROOT}/api"
#: The plans ``/api/me`` marks, by the names the app gives them.
_PLANS = {"premium": "Premium", "adFree": "Ad-free"}


@dataclass(frozen=True)
class Member:
    """What a run needs of the member signed in: the plans and the accounts."""

    plans: frozenset[str]  # "Premium", "Ad-free"
    accounts: tuple[tuple[str, str], ...]  # (platform, username)


class Client:
    def __init__(self, fetcher: Fetcher, *, cookie: str) -> None:
        self._fetcher = fetcher
        self._headers = {
            "Cookie": f"zc_lang=en; {cookie}",
            "Accept": "application/json",
        }

    async def member(self) -> Member:
        """The member signed in, as ``/api/me`` describes them."""
        data = obj(await self._get_json("me"), "the ZetaChess member")
        accounts = objects(data.get("accounts"), "the ZetaChess member's accounts")
        return Member(
            plans=frozenset(
                plan for key, plan in _PLANS.items() if data.get(key) is True
            ),
            accounts=tuple(
                (
                    text(account.get("platform"), "a ZetaChess account's platform"),
                    text(account.get("username"), "a ZetaChess account's username"),
                )
                for account in accounts
            ),
        )

    async def lesson(self, lesson_id: str) -> Any:
        """One of the endgame lessons the API serves."""
        return await self._get_json(f"lessons/{quote(lesson_id, safe='')}")

    async def principles(self, member: Member) -> list[dict[str, Any]]:
        """The principle lessons, which come with an account's progress.

        Every account of a member is served the same lessons, so the first
        account's are asked for; the rest of the answer, the account's
        progress, is left out.
        """
        if not member.accounts:
            raise FetchError(
                "ZetaChess lists no chess account for this member, and the "
                "principle lessons are served only for one; set one up in the app",
                status=403,
            )
        platform, username = (quote(part, safe="") for part in member.accounts[0])
        data = await self._get_json(f"accounts/{platform}/{username}/principles")
        return objects(
            obj(data, "the ZetaChess principles").get("principles"),
            "the ZetaChess principle lessons",
        )

    async def _get_json(self, path: str) -> Any:
        url = f"{BASE}/{path}"
        body = await self._fetcher.get_text(url, headers=self._headers)
        try:
            return json.loads(body)
        except ValueError:
            # The body is left out: it may be a sign-in page, and the request
            # carried the session.
            raise FetchError(f"{url}: response body is not JSON") from None
