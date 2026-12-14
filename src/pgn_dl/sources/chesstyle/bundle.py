"""Content compiled into Chesstyle's JavaScript.

Chesstyle is a single-page app: every page is the same small shell naming one
entry script, and the entry script lists the chunks the app loads on demand
(Vite's ``__vite__mapDeps``). The curriculum, the opening courses and the
concept reference are each in a chunk named after one of the modules built into
it, such as ``assets/learnConcepts-DRw2xfim.js``. The hash changes with every
build, so the chunk is found by its name in the entry script, then confirmed by
a marker in its text. All of it is public, so no session is sent.
"""

from __future__ import annotations

import re

from ...core.fetch import Fetcher, FetchError

ROOT = "https://chesstyle.net"
#: A page of the app. Every page names the same entry script.
PAGE = f"{ROOT}/learn/"

_ENTRY = re.compile(r'<script type="module"[^>]*\ssrc="(/[^"]+\.js)"')


async def find_chunk(fetcher: Fetcher, stem: str, marker: str) -> str:
    """The text of the chunk built from the module named ``stem``.

    Of the chunks with that name, it is the first containing ``marker``.
    """
    entry = _ENTRY.search(await fetcher.get_text(PAGE, headers={}))
    if entry is None:
        raise FetchError("found no entry script on chesstyle.net; the site has changed")
    script = await fetcher.get_text(ROOT + entry.group(1), headers={})
    chunk = re.compile(rf"assets/{re.escape(stem)}-[\w-]+\.js")
    for name in dict.fromkeys(chunk.findall(script)):
        if f"/{name}" == entry.group(1):
            continue
        text = await fetcher.get_text(f"{ROOT}/{name}", headers={})
        if marker in text:
            return text
    raise FetchError(
        f"no chesstyle.net chunk named {stem!r} contains {marker!r}; "
        "the site has changed"
    )
