"""What the readers of the listing pages need to give the addresses of the photos."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from urllib.parse import quote, urlsplit

from boligradar.model import Photo

# The servers that hold the photos of the agents. A page is data from others, so no other address counts.
_SERVERS = re.compile(
    r"[a-z0-9-]+\.mindworking\.eu|cdn\.danbolig\.dk|billeder\.edc\.dk|lokalbolig\.io"
    r"|mediaserver\.prod\.realequity\.dk"
)
# Several agents show rooms that a computer furnished, and mark them so. They do not show the home.
_COMPUTER_MADE = re.compile(r"visualiser|\bvisual\b|illustration|\bAI\b", re.IGNORECASE)
_WIDTH = 1200


def photos(found: Iterable[Photo]) -> tuple[Photo, ...]:
    """The photos that show the home, without repeats, in the order of the page."""
    return tuple(_checked(found))


def _checked(found: Iterable[Photo]) -> Iterator[Photo]:
    seen: set[str] = set()
    for photo in found:
        parts = urlsplit(photo.url)
        is_known = parts.scheme == "https" and _SERVERS.fullmatch(parts.netloc)
        if is_known and photo.url not in seen and not _COMPUTER_MADE.search(photo.caption or ""):
            seen.add(photo.url)
            yield photo


def smaller(url: str) -> str:
    """The address of a copy that is large enough for us, on the servers of Mindworking.

    The page adds settings to the address that can change, so we leave them out.
    """
    return f"{url.partition('?')[0]}?w={_WIDTH}"


def realequity_photo(url: str) -> str:
    """The full address of a photo, from an address such as "/media/images/…/Stue 1.jpg/lg"."""
    path = url.partition("/images/")[2]
    if not path:
        raise ValueError("not the address of a photo")
    return f"https://mediaserver.prod.realequity.dk/images/{quote(path, safe='/%')}"
