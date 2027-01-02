from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal

from boligradar.model import (
    Address,
    Area,
    Checked,
    CoveredParking,
    Home,
    HomeType,
    Listing,
    ListingFields,
    ParkingKind,
    Status,
    Surroundings,
)
from boligradar.search.fields import Subject
from boligradar.search.market import NOBODY, Market

TODAY = date(2026, 6, 1)
CHECKED = datetime(2026, 5, 30, tzinfo=UTC)


def stated(
    number=1,
    day=1,
    status=Status.FOR_SALE,
    own=True,
    in_index=True,
    is_read=True,
    misses=0,
    first_miss=None,
    missed_by=None,
    **fields,
):
    """What one invented listing says. `misses` counts the runs in a row without a page of its seller."""
    return Listing(
        id=number,
        home_id=1,
        source=f"source {number}",
        url="https://source.example/1",
        own=own,
        in_index=in_index,
        agent=None,
        status=status,
        fields=ListingFields(**fields),
        text=None,
        is_read=is_read,
        first_seen=datetime(2026, 5, 1, tzinfo=UTC),
        updated=datetime(2026, 5, day, tzinfo=UTC),
        misses=misses,
        first_miss=first_miss,
        missed_by=missed_by,
    )


def subject(
    number=1,
    postcode="8000",
    home_type=HomeType.HOUSE,
    areas=(),
    calculated=None,
    at_least=None,
    market=NOBODY,
    registers=None,
    **fields,
):
    """An invented home. Numbers in `fields` become exact decimals where the model wants them.

    `registers` has what the public registers found, by their part of `Surroundings`.
    """
    numbers = {
        name: Decimal(str(v)) if isinstance(v, int | float) and not isinstance(v, bool) else v
        for name, v in fields.items()
    }
    home = Home(
        id=number,
        address=Address(street=f"Prøvevej {number}", postcode=postcode, city="Aarhus C"),
        home_type=home_type,
        areas=frozenset(Area.parse(area) for area in areas),
        listings=(stated(**numbers),),
        surroundings=Surroundings(
            **{part: Checked(looked_up=CHECKED, found=found) for part, found in (registers or {}).items()}
        ),
    )
    return Subject(home, TODAY, calculated or {}, at_least or {}, market=market)


def garage(area=None):
    return CoveredParking(kind=ParkingKind.GARAGE, area=area)


def carport(area=None):
    return CoveredParking(kind=ParkingKind.CARPORT, area=area)


def ids(evaluation):
    return [match.subject.home.id for match in evaluation.matches]


def with_market(*subjects):
    """The same homes, each with all of them as the homes for sale."""
    market = Market(one.home for one in subjects)
    return [replace(one, market=market) for one in subjects]
