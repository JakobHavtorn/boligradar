"""The endpoint that finds the position of an address that the user types, such as that of a workplace."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from boligradar.app.storage.address_store import Addresses
from boligradar.model import Address, Point
from boligradar.registers.base import NotFound, Unavailable


class AddressBody(BaseModel):
    street: Annotated[str, Field(min_length=1, max_length=200)]
    postcode: Annotated[str, Field(pattern=r"^\d{4}$")]


class FoundPlaceView(BaseModel):
    point: Point


def place_routes(addresses: Addresses) -> APIRouter:
    routes = APIRouter(prefix="/api/places")

    @routes.post("/find")
    def find(body: AddressBody) -> FoundPlaceView:
        """Ask the address register. A key that is missing or refused has its own reason."""
        [answer] = addresses.lookup([Address(street=body.street, postcode=body.postcode, city="")])
        if isinstance(answer, Unavailable):
            raise HTTPException(503, f"{answer.reason} You can choose the place on the map.")
        if isinstance(answer, NotFound):
            raise HTTPException(
                404,
                "The address register does not know this address. Check the number and the postcode, or "
                "choose the place on the map.",
            )
        return FoundPlaceView(point=(answer.value.longitude, answer.value.latitude))

    return routes
