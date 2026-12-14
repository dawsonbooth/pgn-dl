"""What every ZetaChess kind does alike: the member check, the plan lock, the
numbering, and finding the item a target names."""

from __future__ import annotations

from pathlib import Path

import pytest

from pgn_dl.core.fetch import FetchError, UnknownTarget
from pgn_dl.core.models import Collection, ItemRef
from pgn_dl.core.runner import Options, run
from pgn_dl.javascript import ScriptError
from pgn_dl.sources.zetachess.section import (
    Item,
    PlanRequired,
    SectionExtractor,
    Unnamed,
)
from pgn_dl.sources.zetachess.values import Unreadable

from .conftest import ENTRY, FREE_MEMBER, ROOT, SHELL, SiteFetcher, Status, site


def file_of(collection: Collection) -> str:
    return f"{collection.kind}/{collection.slug}: {collection.name}"


GROUPED = [
    Item("kare", "The square", file_of, group="Pawn endings"),
    Item("karsi-sah", "Opposition – the basics", file_of, group="Pawn endings"),
    Item("lucena", "The Lucena position", file_of, group="Rook endings"),
]


class Things(SectionExtractor):
    # No key: a kind of the tests' own, which the registry never sees.
    source, kind = "zetachess", "things"
    title = "Endgame things"
    noun = "thing"
    listed = GROUPED

    async def items(self, app, client, member):
        return self.listed


class PremiumThings(Things):
    plans = ("Premium",)


class PuzzleThings(Things):
    plans = ("Premium", "Ad-free")


class Reads:
    """Unnamed items, and the ids of those read."""

    def __init__(self) -> None:
        self.read: list[str] = []

    def item(self, id: str, name: str, group: str = "") -> Unnamed:
        async def read() -> Item:
            self.read.append(id)
            return Item(id, name, file_of, group)

        return Unnamed(id, read, group)


async def discovered(extractor: Things, pages: dict | None = None):
    fetcher = SiteFetcher(pages or site([]))
    collection, refs = await extractor.discover(fetcher)
    return collection, refs, fetcher


@pytest.mark.parametrize(
    "target", ["", "  ", "https://zetachess.com/", "zetachess.com/giris"]
)
def test_a_target_is_an_id_or_a_name_not_an_address(target: str) -> None:
    with pytest.raises(ValueError, match="id or name"):
        Things(target)


async def test_a_run_needs_a_saved_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PGN_DL_PROFILE", str(tmp_path))
    fetcher = SiteFetcher(site([]))
    with pytest.raises(FetchError, match="pgn-dl login zetachess"):
        await Things("kare").discover(fetcher)
    assert fetcher.requests == []


@pytest.mark.usefixtures("signed_in")
async def test_the_member_is_asked_for_before_the_app() -> None:
    _, _, fetcher = await discovered(Things("kare"))
    assert fetcher.urls[:2] == [f"{ROOT}/api/me", SHELL]


@pytest.mark.usefixtures("signed_in")
async def test_a_refused_session_ends_the_run_before_the_app() -> None:
    fetcher = SiteFetcher(site([]) | {f"{ROOT}/api/me": Status(401)})
    with pytest.raises(FetchError) as caught:
        await Things("kare").discover(fetcher)
    assert caught.value.status == 401
    assert fetcher.urls == [f"{ROOT}/api/me"]


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize("member", [FREE_MEMBER, FREE_MEMBER | {"adFree": True}])
async def test_a_premium_kind_is_refused_to_a_member_without_premium(
    member: dict[str, object],
) -> None:
    fetcher = SiteFetcher(site([]) | {f"{ROOT}/api/me": member})
    with pytest.raises(
        PlanRequired,
        match="Endgame things is for members with Premium, which this account",
    ) as caught:
        await PremiumThings("kare").discover(fetcher)
    # 403: the runner suggests no login, which would not change the plan.
    assert caught.value.status == 403
    assert fetcher.urls == [f"{ROOT}/api/me"]


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize("plan", ["premium", "adFree"])
async def test_a_kind_for_two_plans_takes_a_member_with_either(plan: str) -> None:
    pages = site([]) | {f"{ROOT}/api/me": FREE_MEMBER | {plan: True}}
    _, refs, _ = await discovered(PuzzleThings("kare"), pages)
    assert [ref.id for ref in refs] == ["kare"]


@pytest.mark.usefixtures("signed_in")
async def test_a_kind_for_two_plans_names_both_to_a_member_with_neither() -> None:
    fetcher = SiteFetcher(site([]) | {f"{ROOT}/api/me": FREE_MEMBER})
    with pytest.raises(
        PlanRequired, match="is for members with Premium or Ad-free, which"
    ):
        await PuzzleThings("kare").discover(fetcher)


@pytest.mark.usefixtures("signed_in")
async def test_a_premium_member_may_download_a_premium_kind() -> None:
    _, refs, fetcher = await discovered(PremiumThings("kare"))
    assert [ref.id for ref in refs] == ["kare"]
    assert ROOT + ENTRY in fetcher.urls


@pytest.mark.usefixtures("signed_in")
async def test_an_item_is_numbered_within_its_group_in_the_app_s_order() -> None:
    collection, refs, _ = await discovered(Things("lucena"))
    assert (collection.kind, collection.slug) == ("things", "endgame-things")
    assert refs == [
        ItemRef(id="lucena", path=("02-rook-endings", "01-the-lucena-position"))
    ]


@pytest.mark.usefixtures("signed_in")
async def test_a_kind_without_groups_is_flat(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        Things, "listed", [Item(i.id, i.name, file_of) for i in GROUPED]
    )
    _, refs, _ = await discovered(Things("lucena"))
    assert refs == [ItemRef(id="lucena", path=("03-the-lucena-position",))]


@pytest.mark.usefixtures("signed_in")
async def test_a_file_is_named_by_the_english_name_without_accents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        Things,
        "listed",
        [Item("rotlewi-rubinstein", "Rotlewi – Rubinstein, Łódź 1907", file_of)],
    )
    _, refs, _ = await discovered(Things("rotlewi-rubinstein"))
    assert refs[0].path == ("01-rotlewi-rubinstein-lodz-1907",)


@pytest.mark.usefixtures("signed_in")
@pytest.mark.parametrize(
    "target",
    ["karsi-sah", "KARSI-SAH", "Opposition – the basics", " opposition -  THE Basics "],
)
async def test_an_item_is_found_by_its_id_or_its_english_name(target: str) -> None:
    _, refs, _ = await discovered(Things(target))
    assert [ref.id for ref in refs] == ["karsi-sah"]


@pytest.mark.usefixtures("signed_in")
async def test_a_name_is_matched_without_its_accents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(Things, "listed", [Item("reti", "The Réti manoeuvre", file_of)])
    _, refs, _ = await discovered(Things("the reti manoeuvre"))
    assert [ref.id for ref in refs] == ["reti"]


@pytest.mark.usefixtures("signed_in")
async def test_an_id_wins_over_another_item_s_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        Things,
        "listed",
        [Item("kare", "The square", file_of), Item("kare-2", "Kare", file_of)],
    )
    _, refs, _ = await discovered(Things("kare"))
    assert [ref.id for ref in refs] == ["kare"]


@pytest.mark.usefixtures("signed_in")
async def test_a_name_two_items_share_is_refused_naming_their_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        Things,
        "listed",
        [Item("kare", "The square", file_of), Item("kare-2", "The Square", file_of)],
    )
    with pytest.raises(UnknownTarget, match="more than one .*: kare, kare-2"):
        await discovered(Things("the square"))


@pytest.mark.usefixtures("signed_in")
async def test_a_target_naming_nothing_is_refused() -> None:
    with pytest.raises(
        UnknownTarget, match="ZetaChess's Endgame things has no thing 'philidor'"
    ):
        await discovered(Things("philidor"))


@pytest.mark.usefixtures("signed_in")
async def test_the_item_s_file_is_written_at_fetch_for_the_kind_s_collection() -> None:
    extractor = Things("lucena")
    _, refs, fetcher = await discovered(extractor)
    item = await extractor.fetch(fetcher, refs[0])
    assert item.pgn == "things/endgame-things: Endgame things"


@pytest.mark.usefixtures("signed_in")
async def test_an_unnamed_item_is_read_only_when_its_id_is_the_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reads = Reads()
    monkeypatch.setattr(
        Things,
        "listed",
        [
            GROUPED[0],
            reads.item("lucena", "The Lucena position", "Rook endings"),
            reads.item("philidor", "The Philidor position", "Rook endings"),
        ],
    )
    await discovered(Things("kare"))
    assert reads.read == []
    _, refs, _ = await discovered(Things("PHILIDOR"))
    assert reads.read == ["philidor"]
    assert refs == [
        ItemRef("philidor", ("02-rook-endings", "02-the-philidor-position"))
    ]


@pytest.mark.usefixtures("signed_in")
async def test_a_name_is_matched_against_every_item_unnamed_ones_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reads = Reads()
    monkeypatch.setattr(
        Things,
        "listed",
        [
            reads.item("lucena", "The Lucena position"),
            reads.item("philidor", "The Philidor position"),
        ],
    )
    _, refs, _ = await discovered(Things("the philidor position"))
    assert reads.read == ["lucena", "philidor"]
    assert refs == [ItemRef("philidor", ("02-the-philidor-position",))]


@pytest.mark.usefixtures("signed_in")
async def test_items_a_target_cannot_tell_apart_fail(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        Things,
        "listed",
        [Item("kare", "The square", file_of), Item("Kare", "Kare", file_of)],
    )
    with pytest.raises(Unreadable, match="more than one thing with the id kare"):
        await discovered(Things("lucena"))


@pytest.mark.usefixtures("signed_in")
async def test_a_script_in_another_shape_is_a_changed_site_not_an_old_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def changed(self, app, client, member):
        raise ScriptError("the ZetaChess script has no things; the site has changed")

    monkeypatch.setattr(Things, "items", changed)
    lines: list[str] = []
    report = await run(
        Things("kare"),
        SiteFetcher(site([])),
        Options(out=tmp_path / "out", delay=0.0),
        echo=lines.append,
    )
    assert report.stopped
    assert any("has no things; the site has changed" in line for line in lines)
    assert any("a re-run will not help" in line for line in lines)
    assert not any("pgn-dl login" in line for line in lines)
