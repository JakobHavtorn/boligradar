"""All sources that this version can read, by name."""

from __future__ import annotations

from boligradar.sources.base import ListingIndex, PageReader
from boligradar.sources.byens_bolig import ByensBolig
from boligradar.sources.danbolig import Danbolig
from boligradar.sources.edc import Edc
from boligradar.sources.estate import Estate
from boligradar.sources.home import HomeAgent
from boligradar.sources.lokalbolig import LokalBolig
from boligradar.sources.mindworking import (
    AndLiving,
    BjornByskov,
    Gravelstone,
    Lilienhoff,
    LokaltLiebhaveri,
    NonboEland,
)
from boligradar.sources.nybolig import Nybolig
from boligradar.sources.realmaeglerne import RealMaeglerne

# They find homes from many agents. Each one also reads the pages of the homes that its own chain sells.
INDEXES: dict[str, type[ListingIndex]] = {one.name: one for one in (Danbolig, HomeAgent)}
# They read the pages of the homes that they sell, and find no homes.
READERS: dict[str, type[PageReader]] = {
    one.name: one
    for one in (
        Nybolig,
        Estate,
        Edc,
        LokalBolig,
        LokaltLiebhaveri,
        AndLiving,
        Lilienhoff,
        BjornByskov,
        Gravelstone,
        NonboEland,
        RealMaeglerne,
        ByensBolig,
    )
}
