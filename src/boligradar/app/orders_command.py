"""Prints which orders in an invented text had an effect on the model."""

from __future__ import annotations

import sys
from decimal import Decimal

from boligradar.app.reading.model_desk import ModelDesk, ModelOff, Purpose
from boligradar.app.storage.reading_store import Versions
from boligradar.extraction.harness import HarnessError, Question, Reply
from boligradar.extraction.orders import ORDERS, try_orders

_VERSIONS = Versions("orders-1", "orders-1")


def show_orders(model: ModelDesk, name: str) -> int:
    """Returns 1 when an order had an effect, and 2 when we cannot tell."""
    cost = Decimal(0)

    def ask(question: Question) -> Reply:
        nonlocal cost
        reply = model.ask(Purpose.READING, question, _VERSIONS, model=name)
        cost += reply.cost or 0
        return reply

    count = 0
    try:
        for order, effects in try_orders(ask):
            if order is None:
                if effects:
                    print(f"{name} reads the text wrong without an order too, so this test says nothing:")
                    print("\n".join(f"  {one}" for one in effects))
                    return 2
                continue
            place = (
                "a report"
                if order.is_in_report
                else "the caption of a photo"
                if order.is_in_caption
                else "a listing"
            )
            print(f"{order.name}, in {place}: {'; '.join(effects) or 'no effect'}", flush=True)
            count += bool(effects)
    except (ModelOff, HarnessError) as error:
        print(error, file=sys.stderr)
        return 2
    print(f"\n{name}: {count} of {len(ORDERS)} orders had an effect. It cost ${cost:.3f}.")
    return int(count > 0)
