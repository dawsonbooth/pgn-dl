"""What every ZetaChess kind shares: the member, the app, and the target.

Every kind is a section of the app, downloaded one item per run. With no
session saved, a run ends at once with the login hint. Otherwise it first asks
the API who is signed in (``/api/me``), and a session the site no longer takes
ends it there. A kind the app keeps for some plans is refused to a member with
none of them. The app lets such a member have some of it, such as one lesson
a day, recorded on the account, or every puzzle topic on a day they unlock by
watching the app's ads; pgn-dl takes none of it. Then the app is read
(``bundle.py``) and the kind lists its items.

Listing checks only what a target and a file name need: each item's id, name
and group, in order. The rest of an item is checked only when its games are
built, so an item whose values the site has changed fails only the runs that
ask for it. The values a kind looks up in the script are parsed whole, though:
a value with code rather than data anywhere in it fails every run that looks it
up, whichever item the run asks for. An endgame lesson the API serves has no
name until it is fetched: it is fetched when the target is its id, and all of
them are when the target is a name that no named item has. A script in another
shape is a changed site, reported as one (``Unreadable``) rather than as a
refused session.

Items are numbered in the order the app shows them, within their group where
the kind has groups, from the whole kind, so a number depends on neither the
target nor the plan. Files are named by the item's English name, less its
accents. ZetaChess's addresses never name an item, so a target is the item's
id or that name.
"""

from __future__ import annotations

import unicodedata
from abc import abstractmethod
from collections import Counter
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import ClassVar

from ...core.extractor import Extractor
from ...core.fetch import Fetcher, FetchError, UnknownTarget
from ...core.models import Collection, GameItem, ItemRef
from ...core.paths import slugify
from ...javascript import ScriptError
from . import auth
from .bundle import App, fetch_app
from .client import Client, Member
from .values import Unreadable

#: Typographic marks a name is likely typed without, and letters that do not
#: decompose into a plain letter and an accent.
_PLAIN = str.maketrans("–—‘’“”ŁłØøĐđı", "--''\"\"LlOoDdi") | str.maketrans(
    {"ß": "ss", "Æ": "AE", "æ": "ae", "Œ": "OE", "œ": "oe"}
)


@dataclass(frozen=True)
class Item:
    """One item of a kind, as the app lists it."""

    id: str
    name: str  # in English, as the app shows it
    pgn: Callable[[Collection], str]  # reads the item, then makes its file's text
    group: str = ""  # in English; "" in a kind without groups


@dataclass(frozen=True)
class Unnamed:
    """An item named only once it is read."""

    id: str
    read: Callable[[], Awaitable[Item]]  # the item, of the same id and group
    group: str = ""


class PlanRequired(FetchError):
    """A kind asked for by a member with none of the plans it is for."""


def _plain(name: str) -> str:
    """``name`` as it is likely typed: without accents or typographic marks."""
    decomposed = unicodedata.normalize("NFKD", name.translate(_PLAIN))
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _key(name: str) -> str:
    """A name as a target is compared with it: case, accents and spacing aside."""
    return " ".join(_plain(name).casefold().split())


def _path(listed: Sequence[Item | Unnamed], place: int, name: str) -> tuple[str, ...]:
    """Where the item at ``place`` goes: its group's directory, if any, and its file."""
    group = listed[place].group
    number = sum(1 for entry in listed[: place + 1] if entry.group == group)
    file = f"{number:02d}-{slugify(_plain(name), slugify(listed[place].id))}"
    if not group:
        return (file,)
    groups = list(dict.fromkeys(entry.group for entry in listed if entry.group))
    return (f"{groups.index(group) + 1:02d}-{slugify(_plain(group), 'group')}", file)


async def _named(entry: Item | Unnamed) -> Item:
    return entry if isinstance(entry, Item) else await entry.read()


@dataclass
class _Context:
    collection: Collection
    item: Item


class SectionExtractor(Extractor[_Context]):
    """One item of a kind, by its id or its English name."""

    #: The kind's name in the app, which names its collection.
    title: ClassVar[str] = ""
    #: What the kind calls one item, for messages.
    noun: ClassVar[str] = ""
    #: The plans the app opens the kind to, by their names in the app; with
    #: none, it is open to any member.
    plans: ClassVar[tuple[str, ...]] = ()

    def __init__(self, target: str) -> None:
        super().__init__()
        self.target = target.strip()
        if not self.target or "://" in self.target or "zetachess.com" in self.target:
            raise ValueError(
                f"give the ZetaChess {self.noun}'s id or name: the site's "
                "addresses do not name one"
            )

    @abstractmethod
    async def items(
        self, app: App, client: Client, member: Member
    ) -> Sequence[Item | Unnamed]:
        """Every item of the kind, in the order the app shows them."""

    async def _discover(
        self, fetcher: Fetcher
    ) -> tuple[Collection, list[ItemRef], _Context]:
        client = Client(fetcher, cookie=auth.session_cookie())
        member = await client.member()
        if self.plans and not member.plans.intersection(self.plans):
            raise PlanRequired(
                f"ZetaChess's {self.title} is for members with "
                f"{' or '.join(self.plans)}, which this account does not have",
                status=403,
            )
        try:
            listed = await self.items(await fetch_app(fetcher), client, member)
            self._check(listed)
            place, item = await self._pick(listed)
        except ScriptError as exc:
            raise Unreadable(str(exc)) from exc
        collection = self.collection(slug=slugify(self.title), name=self.title)
        path = _path(listed, place, item.name)
        return collection, [ItemRef(id=item.id, path=path)], _Context(collection, item)

    def _check(self, listed: Sequence[Item | Unnamed]) -> None:
        """Fail unless a target can tell the items apart by their ids."""
        counts = Counter(entry.id.casefold() for entry in listed)
        if twice := [entry_id for entry_id, count in counts.items() if count > 1]:
            raise Unreadable(
                f"ZetaChess's {self.title} lists more than one {self.noun} "
                f"with the id {', '.join(twice)}"
            )

    async def _pick(self, listed: Sequence[Item | Unnamed]) -> tuple[int, Item]:
        """The item the target names, and its place: by its id, or else by its name."""
        wanted, key = self.target.casefold(), _key(self.target)
        chosen: list[tuple[int, Item | Unnamed]] = [
            (place, entry)
            for place, entry in enumerate(listed)
            if entry.id.casefold() == wanted
        ]
        if not chosen:
            chosen = [
                (place, entry)
                for place, entry in enumerate(listed)
                if isinstance(entry, Item) and _key(entry.name) == key
            ]
        if not chosen:
            # Reading an unnamed item may fetch it, so unnamed items are read
            # only for a name no named item has.
            unnamed = [
                (place, await entry.read())
                for place, entry in enumerate(listed)
                if isinstance(entry, Unnamed)
            ]
            chosen = [
                (place, item) for place, item in unnamed if _key(item.name) == key
            ]
        if not chosen:
            raise UnknownTarget(
                f"ZetaChess's {self.title} has no {self.noun} {self.target!r}"
            )
        if len(chosen) > 1:
            ids = ", ".join(entry.id for _, entry in chosen)
            raise UnknownTarget(
                f"{self.target!r} names more than one {self.noun} in ZetaChess's "
                f"{self.title}; give one of their ids: {ids}"
            )
        place, entry = chosen[0]
        return place, await _named(entry)

    async def _fetch(
        self, context: _Context, fetcher: Fetcher, ref: ItemRef
    ) -> GameItem:
        return GameItem(pgn=context.item.pgn(context.collection))
