from datetime import UTC, date, datetime
from decimal import Decimal

from boligradar.model import (
    Address,
    Area,
    CoveredParking,
    Home,
    HomeType,
    ListingFields,
    ParkingKind,
    Status,
)
from boligradar.search.fields import Subject

TODAY = date(2026, 6, 1)


def subject(
    number=1, postcode="8000", home_type=HomeType.HOUSE, areas=(), calculated=None, at_least=None, **fields
):
    """An invented home. Numbers in `fields` become exact decimals where the model wants them."""
    numbers = {name: Decimal(str(v)) if isinstance(v, int | float) else v for name, v in fields.items()}
    home = Home(
        id=number,
        address=Address(street=f"Prøvevej {number}", postcode=postcode, city="Aarhus C"),
        home_type=home_type,
        status=Status.FOR_SALE,
        areas=frozenset(Area.parse(area) for area in areas),
        fields=ListingFields(**numbers),
        source="fake",
        url="https://source.example/1",
        own=True,
        agent=None,
        text=None,
        is_read=True,
        first_seen=datetime(2026, 5, 1, tzinfo=UTC),
        updated=datetime(2026, 5, 1, tzinfo=UTC),
    )
    return Subject(home, TODAY, calculated or {}, at_least or {})


def garage(area=None):
    return CoveredParking(kind=ParkingKind.GARAGE, area=area)


def carport(area=None):
    return CoveredParking(kind=ParkingKind.CARPORT, area=area)


def ids(evaluation):
    return [match.subject.home.id for match in evaluation.matches]
