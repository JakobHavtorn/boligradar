"""Finds the fields that may already answer a question of the household."""

from __future__ import annotations

import re
from collections.abc import Mapping

from boligradar.facts import FACTS
from boligradar.model import Sentence
from boligradar.search.fields import FIELDS

# Danish and English words for what the listings and the registers state. The facts have their own words.
_WORDS: Mapping[str, str] = {
    "price": r"\bpris|\bprice|\bdyr\b|\bbillig|expensive|cheap",
    "owner_cost": r"ejerudgift|owner cost",
    "association_fee": r"fællesudgift|association fee",
    "monthly_cost": r"månedlig|monthly|a month",
    "heating_cost": r"varmeregning|varmeudgift|heating cost|heating bill",
    "days_on_market": r"liggetid|on the market",
    "living_area": r"boligareal|living area",
    "plot_size": r"\bgrund|\bplot",
    "rooms": r"hvor mange værelser|how many rooms",
    "bathrooms": r"badeværelser|bathrooms|two bath|to bade",
    "toilets": r"toilet",
    "floors": r"hvor mange etager|how many floors|storeys",
    "floor": r"\bstueetage|\bi stuen\b|ground floor|hvilken etage|which floor",
    "build_year": r"byggeår|build year|how old|hvor gammel",
    "energy_label": r"energimærk|energy label",
    "heating": r"varmepumpe|fjernvarme|gasfyr|oliefyr|heat pump|district heating|\bheated",
    "roof": r"tagtype|tegltag|stråtag|thatch|asbest",
    "basement_area": r"kælder|basement|cellar",
    "road_noise": r"støj|\btrafik|noise|noisy|traffic|\blarm",
    "shop_distance": r"supermarked|dagligvare|supermarket|grocer",
    "school_distance": r"\bskole|school",
    "daycare_distance": r"børnehave|vuggestue|daycare|kindergarten",
    "station_distance": r"\bstation|\btrain|\btog\b",
    "park_distance": r"\bpark\b|\bparken\b",
    "forest_distance": r"\bskov|forest|woods",
    "coast_distance": r"\bstrand|\bkyst|beach|coast",
    "lake_distance": r"\bsø\b|\bsøen|\bsøer|\blakes?\b",
}


def similar_fields(text: str) -> list[Sentence]:
    """The labels of the fields that are about the same thing as the question."""
    asked = " ".join(text.casefold().split())
    patterns = {**{key: fact.words for key, fact in FACTS.items()}, **_WORDS}
    return [
        FIELDS[key].label
        for key, pattern in patterns.items()
        if key in FIELDS and pattern and re.search(pattern, asked)
    ]
