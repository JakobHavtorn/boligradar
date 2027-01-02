"""The endpoints for the earlier sales of a home."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, HTTPException

from boligradar.app.storage.home_store import HomeStore
from boligradar.app.storage.sale_store import SaleStore
from boligradar.model import Sale, TextKey, sentence
from boligradar.registers.pasted_sales import read_sales

_LONGEST_TEXT = 200_000  # characters. A whole page of OIS is much shorter.


def sale_routes(homes: HomeStore, sales: SaleStore) -> APIRouter:
    routes = APIRouter(prefix="/api")

    @routes.put("/homes/{home_id}/sales", status_code=204)
    def write_sales(home_id: int, body: list[Sale]) -> None:
        if homes.get(home_id) is None:
            raise HTTPException(404, sentence(TextKey.ERROR_NO_SUCH_HOME))
        sales.replace(home_id, body)

    @routes.post("/sales/read")
    def read_pasted(text: Annotated[str, Body(embed=True, max_length=_LONGEST_TEXT)]) -> list[Sale]:
        """The sales in text that the user copied. It stores nothing, so the user can check them first."""
        return read_sales(text)

    return routes
