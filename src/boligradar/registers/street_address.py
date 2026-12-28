"""Takes a written Danish address apart, so that code can compare it with the address register."""

from __future__ import annotations

import re
import unicodedata
from typing import NamedTuple

_STREET = re.compile(
    r"(?P<street>.*?[^\W\d].*?)\s+(?P<number>\d{1,3})\s*(?P<letter>[A-ZÆØÅ])?\s*(?:,\s*(?P<rest>.*))?",
    re.IGNORECASE,
)
_FLOOR = re.compile(r"(?P<floor>st|kl|\d{1,2})\.?(?:[\s,]+(?P<door>tv|th|mf|\d{1,4}|[a-z]\d{0,3})\.?)?", re.I)
_WORDS = {
    "alle": ("allé",),
    "skt": ("sankt", "sct", "sct.", "skt."),
    "gl": ("gammel", "gl."),
    "dr": ("doktor", "dr."),
    "ndr": ("nordre", "ndr."),
    "sdr": ("søndre", "sdr."),
}
_SHORT = {long: short for short, forms in _WORDS.items() for long in forms}


class StreetAddress(NamedTuple):
    """The parts of an address. A part that is not written is empty."""

    street: str
    number: str
    letter: str
    floor: str
    door: str
    postcode: str

    @classmethod
    def parse(cls, street: str, postcode: str) -> StreetAddress | None:
        """None when the text is not one address, such as a name without a number, or "12-14"."""
        written = _STREET.fullmatch(street.strip())
        if written is None:
            return None
        floor, door = "", ""
        for part in filter(None, [written["rest"]]):
            level = _FLOOR.fullmatch(part.strip())
            if level is None:
                # A place name can follow the number. Then the text has no floor that we can read.
                if re.search(r"\d", part):
                    return None
                continue
            floor, door = level["floor"].lower(), (level["door"] or "").lower()
        return cls(
            written["street"], written["number"], (written["letter"] or "").upper(), floor, door, postcode
        )

    @property
    def normalised(self) -> StreetAddress:
        """The same address with the street in plain letters. Equal addresses give equal results."""
        return self._replace(street=self.plain(self.street))

    @property
    def building(self) -> StreetAddress:
        """The house number alone."""
        return self._replace(floor="", door="")

    @staticmethod
    def plain(street: str) -> str:
        """A street without what people write in different ways: capitals, dots, spaces and short forms."""
        words = (_SHORT.get(word, word) for word in street.casefold().split())
        text = "".join(words).replace("aa", "å")
        # Accents go, but æ, ø and å are letters of their own.
        text = "".join(
            letter if letter == "å" else unicodedata.normalize("NFD", letter)[0]
            for letter in unicodedata.normalize("NFC", text)
        )
        return re.sub(r"[^\w]", "", text)

    def is_same_as(self, other: StreetAddress) -> bool:
        """Whether both name the same address. Only the way of writing the street may differ."""
        return self.normalised == other.normalised

    def may_be(self, other: StreetAddress) -> bool:
        """Whether the addresses differ only in a letter, floor or door that one of them leaves out."""
        one, two = self.normalised, other.normalised
        if (one.street, one.number, one.postcode) != (two.street, two.number, two.postcode):
            return False
        details = zip((one.letter, one.floor, one.door), (two.letter, two.floor, two.door), strict=True)
        return all(a == b or not a or not b for a, b in details)
