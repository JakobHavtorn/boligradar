"""What the API sends to the page. Numbers are for display, so exact decimals become plain numbers here."""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from boligradar.model import Home, HomeType


class HomeView(BaseModel):
    id: int
    street: str
    postcode: str
    city: str
    home_type: HomeType
    price: float | None
    living_area: float | None
    rooms: int | None

    @classmethod
    def of(cls, home: Home) -> HomeView:
        return cls(
            id=home.id,
            **home.address.model_dump(),
            home_type=home.home_type,
            price=_plain(home.fields.price),
            living_area=_plain(home.fields.living_area),
            rooms=home.fields.rooms,
        )


def _plain(value: Decimal | None) -> float | None:
    return None if value is None else float(value)
