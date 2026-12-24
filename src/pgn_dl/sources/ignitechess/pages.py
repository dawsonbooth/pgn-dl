"""IgniteChess's pages: their addresses, and the JSON the server puts in them.

The site is also in Greek, under /el. A URL there downloads the English item.
"""

from __future__ import annotations

import json
import re
from typing import Any

from ...core.fetch import FetchError

ROOT = "https://ignitechess.com"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
HOST = r"https?://(?:www\.)?ignitechess\.com(?:/el)?"


def under(path: str) -> tuple[re.Pattern[str], ...]:
    """The URL patterns of ``path`` and the pages under it, for ``url_patterns``."""
    return (re.compile(rf"^{HOST}/{path}(?:[/?#]|$)", re.IGNORECASE),)


def match_target(pattern: re.Pattern[str], target: str, noun: str) -> re.Match[str]:
    """``target`` matched by ``pattern``, less any ?query or #fragment."""
    m = pattern.match(target.strip().split("#", 1)[0].split("?", 1)[0])
    if m is None:
        raise ValueError(f"could not read an IgniteChess {noun} from {target!r}")
    return m


def embedded(html: str, script_id: str, url: str) -> Any:
    """The JSON in the script tag ``script_id`` of the page at ``url``."""
    m = re.search(
        rf'<script\b[^>]*\bid="{script_id}"[^>]*>(.*?)</script>', html, re.DOTALL
    )
    if m is None:
        raise FetchError(f"found no {script_id} on {url}; the site has changed")
    return json.loads(m[1])
