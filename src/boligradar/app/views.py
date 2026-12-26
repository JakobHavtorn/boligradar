"""What the API sends to the page. Numbers are for display, so exact decimals become plain numbers here."""

from __future__ import annotations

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
            **home.fields.model_dump(),
        )
