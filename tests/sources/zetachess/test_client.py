"""The API client: the member's plan and accounts, the endgame lessons and the
principle lessons, each asked for in English with the saved session."""

from __future__ import annotations

import pytest

from pgn_dl.core.fetch import FetchError
from pgn_dl.sources.zetachess.client import Client, Member
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import COOKIE, FREE_MEMBER, MEMBER, ROOT, SESSION, SiteFetcher, Status

LUCENA = {"id": "lucena", "name": "Lucena position: building a bridge"}
#: The answer mixes the curated lessons with the member's own progress.
PRINCIPLES = {
    "skills": [{"principleId": "rok", "violations": 3}],
    "principles": [{"id": "rok", "name": "Castle early"}],
    "recentViolations": [],
    "badges": 2,
    "latestGameViolations": 0,
}
TWO_ACCOUNTS = (("chesscom", "tester"), ("lichess", "tester2"))
PREMIUM = frozenset({"Premium"})


def client(pages: dict[str, object]) -> tuple[Client, SiteFetcher]:
    fetcher = SiteFetcher(pages)
    return Client(fetcher, cookie=f"zc.session={SESSION}"), fetcher


async def test_the_member_is_asked_for_in_english_with_the_session() -> None:
    api, fetcher = client({f"{ROOT}/api/me": MEMBER})
    assert await api.member() == Member(
        plans=frozenset({"Premium", "Ad-free"}), accounts=TWO_ACCOUNTS
    )
    assert fetcher.requests == [
        (f"{ROOT}/api/me", {"Cookie": COOKIE, "Accept": "application/json"})
    ]


@pytest.mark.parametrize(
    ("marked", "plans"),
    [
        ({}, set()),
        ({"premium": True}, {"Premium"}),
        ({"adFree": True}, {"Ad-free"}),
    ],
)
async def test_a_member_has_the_plans_the_api_marks_true(
    marked: dict[str, object], plans: set[str]
) -> None:
    api, _ = client({f"{ROOT}/api/me": FREE_MEMBER | marked})
    assert (await api.member()).plans == plans


async def test_a_refused_session_keeps_its_status() -> None:
    # The runner gives the login hint for a 401 before anything is listed.
    api, _ = client({f"{ROOT}/api/me": Status(401)})
    with pytest.raises(FetchError) as caught:
        await api.member()
    assert caught.value.status == 401


async def test_a_body_that_is_not_json_fails_without_the_body() -> None:
    api, _ = client({f"{ROOT}/api/me": "<html>Sign in</html>"})
    with pytest.raises(FetchError, match="is not JSON") as caught:
        await api.member()
    assert "Sign in" not in str(caught.value)


async def test_a_member_in_another_shape_fails() -> None:
    api, _ = client(
        {f"{ROOT}/api/me": MEMBER | {"accounts": [{"platform": "lichess"}]}}
    )
    with pytest.raises(Unreadable, match="username is not text"):
        await api.member()


async def test_an_endgame_lesson_is_asked_for_by_its_id() -> None:
    api, fetcher = client({f"{ROOT}/api/lessons/lucena": LUCENA})
    assert await api.lesson("lucena") == LUCENA
    assert fetcher.urls == [f"{ROOT}/api/lessons/lucena"]


async def test_the_principle_lessons_come_through_the_member_s_first_account() -> None:
    api, _ = client({f"{ROOT}/api/accounts/chesscom/tester/principles": PRINCIPLES})
    member = Member(plans=PREMIUM, accounts=TWO_ACCOUNTS)
    # Only the lessons: the rest of the answer is the member's own.
    assert await api.principles(member) == [{"id": "rok", "name": "Castle early"}]


async def test_principle_lessons_under_another_key_fail() -> None:
    renamed = {k: v for k, v in PRINCIPLES.items() if k != "principles"}
    api, _ = client({f"{ROOT}/api/accounts/chesscom/tester/principles": renamed})
    member = Member(plans=PREMIUM, accounts=TWO_ACCOUNTS)
    with pytest.raises(Unreadable, match="principle lessons are missing"):
        await api.principles(member)


async def test_an_account_s_name_is_quoted_in_the_path() -> None:
    api, fetcher = client({f"{ROOT}/api/accounts/zeta/a%20b/principles": PRINCIPLES})
    await api.principles(Member(plans=PREMIUM, accounts=(("zeta", "a b"),)))
    assert fetcher.urls == [f"{ROOT}/api/accounts/zeta/a%20b/principles"]


async def test_a_member_with_no_account_cannot_read_the_principle_lessons() -> None:
    api, fetcher = client({})
    with pytest.raises(FetchError, match="no chess account") as caught:
        await api.principles(Member(plans=PREMIUM, accounts=()))
    # Not the session's fault: no login hint.
    assert caught.value.status == 403
    assert fetcher.requests == []
