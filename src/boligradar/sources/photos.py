"""What the readers of the listing pages need to give the addresses of the photos."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from urllib.parse import quote, urlsplit

from boligradar.model import Photo

# The servers that hold the photos of the agents. A page is data from others, so no other address counts.
# The page may show pictures from these only. A star stands for one part of a name.
SERVERS = (
    "*.mindworking.eu",
    "cdn.danbolig.dk",
    "billeder.edc.dk",
    "lokalbolig.io",
    "mediaserver.prod.realequity.dk",
)
_SERVERS = re.compile("|".join(re.escape(one).replace(r"\*", "[a-z0-9-]+") for one in SERVERS))
# Captions of pictures that show how the home could look, such as rooms that a computer furnished.
_NOT_REAL = re.compile(
    r"visualis|\bvisual\b|illustration|render|computer ?gener|\bAI\b|\beksempe?l|\bexample|inspiration"
    r"|manipuler|virtuel\w* (?:indret|møbl|stag)|virtual(?:ly)? stag|\b3D\b",
    re.IGNORECASE,
)
_WIDTH = 1200


def photos(found: Iterable[Photo]) -> tuple[Photo, ...]:
    """The photos that show the home, without repeats, in the order of the page."""
    return tuple(_checked(found))


def _checked(found: Iterable[Photo]) -> Iterator[Photo]:
    seen: set[str] = set()
    for photo in found:
        parts = urlsplit(photo.url)
        is_known = parts.scheme == "https" and _SERVERS.fullmatch(parts.netloc)
        # A floor plan is always a drawing.
        is_real = photo.is_floor_plan or not _NOT_REAL.search(photo.caption or "")
        if is_known and is_real and photo.url not in seen:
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
