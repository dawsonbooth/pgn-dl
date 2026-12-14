"""Chesstyle URLs: which pages a command owns, and what a target names."""

from __future__ import annotations

import re

SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
HOST = r"https?://(?:www\.)?chesstyle\.net"


def under(path: str) -> tuple[re.Pattern[str], ...]:
    """The URL patterns of the pages under ``path``, for ``url_patterns``."""
    return (re.compile(rf"^{HOST}/{path}/", re.IGNORECASE),)


def slug_from(target: str, path: str, noun: str) -> str:
    """The slug in a target: the URL of a page under ``path``, or the slug."""
    # A share link's ?query or an in-page #fragment does not address the page.
    cleaned = target.strip().split("#", 1)[0].split("?", 1)[0]
    m = re.match(rf"^(?:{HOST}/{path}/)?({SLUG})/?$", cleaned, re.IGNORECASE)
    if m is None:
        raise ValueError(f"could not read a Chesstyle {noun} from {target!r}")
    return m.group(1).lower()
