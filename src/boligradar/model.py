"""Types that all modules share. This module imports nothing else from Boligradar."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from functools import cached_property
from itertools import pairwise
from typing import Annotated, Literal, Self, get_args

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, model_validator


def plain_number(value: Decimal) -> int | float:
    """A number for JSON. Whole numbers stay whole."""
    return int(value) if value == value.to_integral_value() else float(value)


Number = Annotated[
    Decimal,
    Field(allow_inf_nan=False),
    PlainSerializer(plain_number, return_type=int | float, when_used="json"),
]


class TextKey(StrEnum):
    """Every sentence that the server can send to the page, by its key.

    `web/src/texts` holds the words of both languages under the same keys, and the type check of the page
    fails when one is missing. `english` is the same sentence for a prompt to a model and for the terminal;
    the page never shows it. Each `{}` takes one value.
    """

    def __new__(cls, key: str, english: str = "") -> TextKey:
        member = str.__new__(cls, key)
        member._value_ = key
        member.english = english
        return member

    # The English words of the key, set by each member above.
    english: str

    # A text that the page shows as it is: an error that we did not plan, or a sentence that was stored
    # before the keys. The page does not know its words, so they stay in English.
    RAW = "raw", "{}"
    # No text at all, such as the note of a field that needs none.
    EMPTY = "empty", ""

    # The name of a field, which the page shows wherever the field stands.
    FIELD_PRICE = "field.price", "Price"
    FIELD_TECHNICAL_PRICE = "field.technical_price", "Technical price of a cooperative home"
    FIELD_PRICE_PER_M2 = "field.price_per_m2", "Price per m²"
    FIELD_PLOT_PRICE_PER_M2 = "field.plot_price_per_m2", "Price per m² of a plot"
    FIELD_PRICE_VS_SIMILAR = "field.price_vs_similar", "Price beside similar homes"
    FIELD_PRICE_VS_POSTCODE = "field.price_vs_postcode", "Price beside the postcode"
    FIELD_OWNER_COST = "field.owner_cost", "Owner cost (ejerudgift)"
    FIELD_ASSOCIATION_FEE = "field.association_fee", "Association fee, in the owner cost"
    FIELD_MONTHLY_COST = "field.monthly_cost", "Monthly cost"
    FIELD_LOAN = "field.loan", "Loan"
    FIELD_MAINTENANCE = "field.maintenance", "Maintenance"
    FIELD_HEATING_COST = "field.heating_cost", "Heating cost"
    FIELD_DAYS_ON_MARKET = "field.days_on_market", "Days on market"
    FIELD_LIVING_AREA = "field.living_area", "Living area"
    FIELD_PLOT_SIZE = "field.plot_size", "Plot"
    FIELD_IS_FOR_ALL_YEAR = "field.is_for_all_year", "Plot for a home all year"
    FIELD_ROOMS = "field.rooms", "Rooms"
    FIELD_BATHROOMS = "field.bathrooms", "Bathrooms"
    FIELD_TOILETS = "field.toilets", "Toilets"
    FIELD_FLOORS = "field.floors", "Number of floors"
    FIELD_FLOOR = "field.floor", "Floor (ground floor is 0)"
    FIELD_HAS_LIFT = "field.has_lift", "Lift"
    FIELD_HAS_COVERED_PARKING = "field.has_covered_parking", "Garage or carport"
    FIELD_OWN_RATING = "field.own_rating", "Our own rating"
    FIELD_GARAGE_AREA = "field.garage_area", "Garage"
    FIELD_CARPORT_AREA = "field.carport_area", "Carport"
    FIELD_COVERED_PARKING_AREA = "field.covered_parking_area", "Garage and carport together"
    FIELD_BUILD_YEAR = "field.build_year", "Build year"
    FIELD_REBUILT_YEAR = "field.rebuilt_year", "Rebuilt or extended"
    FIELD_ENERGY_LABEL = "field.energy_label", "Energy label"
    FIELD_HEATING = "field.heating", "Heating"
    FIELD_ROOF = "field.roof", "Roof"
    FIELD_BASEMENT_AREA = "field.basement_area", "Basement"
    FIELD_ROAD_NOISE = "field.road_noise", "Road noise"
    FIELD_LAKE_ON_PLOT = "field.lake_on_plot", "Lake or pond on the plot"
    FIELD_LAKE_NEARBY = "field.lake_nearby", "Lake or pond within 100 m"
    FIELD_STREAM_ON_PLOT = "field.stream_on_plot", "Stream on the plot"
    FIELD_STREAM_NEARBY = "field.stream_nearby", "Stream within 100 m"
    FIELD_NATURE_SHARE = "field.nature_share", "Protected nature, of the plot"
    FIELD_NATURE_NEARBY = "field.nature_nearby", "Protected nature within 100 m"
    FIELD_WEEKLY_TRAVEL = "field.weekly_travel", "Weekly travel"
    FIELD_LONGEST_TRIP = "field.longest_trip", "Longest trip"
    FIELD_SHOP_DISTANCE = "field.shop_distance", "Distance to supermarket"
    FIELD_SCHOOL_DISTANCE = "field.school_distance", "Distance to school"
    FIELD_DAYCARE_DISTANCE = "field.daycare_distance", "Distance to daycare"
    FIELD_STATION_DISTANCE = "field.station_distance", "Distance to station"
    FIELD_PARK_DISTANCE = "field.park_distance", "Distance to park"
    FIELD_FOREST_DISTANCE = "field.forest_distance", "Distance to forest"
    FIELD_COAST_DISTANCE = "field.coast_distance", "Distance to coast"
    FIELD_LAKE_DISTANCE = "field.lake_distance", "Distance to lake"
    FIELD_CONDITION = "field.condition", "Overall condition"
    FIELD_ROOF_YEAR = "field.roof_year", "Roof replaced"
    FIELD_WINDOWS_YEAR = "field.windows_year", "Windows replaced"
    FIELD_KITCHEN_YEAR = "field.kitchen_year", "Kitchen renewed"
    FIELD_BATHROOM_YEAR = "field.bathroom_year", "Bathroom renewed"
    FIELD_BEDROOMS = "field.bedrooms", "Bedrooms"
    FIELD_HOME_OFFICE = "field.home_office", "Home office"
    FIELD_GUEST_ROOM = "field.guest_room", "Guest room"
    FIELD_OPEN_KITCHEN = "field.open_kitchen", "Open kitchen"
    FIELD_UTILITY_ROOM = "field.utility_room", "Utility room"
    FIELD_ON_ONE_FLOOR = "field.on_one_floor", "Everything on one floor"
    FIELD_GARDEN_DIRECTION = "field.garden_direction", "Garden faces"
    FIELD_PRIVATE_GARDEN = "field.private_garden", "Private garden"
    FIELD_UNUSED_ATTIC = "field.unused_attic", "Unused attic"
    FIELD_VIEW = "field.view", "View"
    FIELD_BALCONY = "field.balcony", "Balcony"
    FIELD_BALCONY_DIRECTION = "field.balcony_direction", "Balcony faces"
    FIELD_WITHOUT_LIABILITY = "field.without_liability", "Seller takes no liability"
    FIELD_GARAGE_PLACEMENT = "field.garage_placement", "Garage or carport stands"
    FIELD_KITCHEN_STATE = "field.kitchen_state", "State of the kitchen"
    FIELD_BATHROOM_STATE = "field.bathroom_state", "State of the bathroom"
    FIELD_FLOOR_COVERING = "field.floor_covering", "Floors in the rooms"
    FIELD_FINISH = "field.finish", "Finish"
    FIELD_ROOF_STATE = "field.roof_state", "State of the roof"
    FIELD_DAYLIGHT = "field.daylight", "Daylight"
    FIELD_BEDROOM_LAYOUT = "field.bedroom_layout", "Bedrooms are"
    FIELD_ELECTRICAL_STATE = "field.electrical_state", "State of the electrical installations"

    # What each field measures, with its unit, so that the user can choose it before adding it.
    HELP_PRICE = "help.price", "The price that the seller asks for, in kroner."
    HELP_TECHNICAL_PRICE = (
        "help.technical_price",
        "The technical price of the share: its price, plus its part of the debt of the association, minus "
        "its part of its assets, in kroner.",
    )
    HELP_PRICE_PER_M2 = "help.price_per_m2", "The price of each m² of living area."
    HELP_PLOT_PRICE_PER_M2 = "help.plot_price_per_m2", "The price of each m² of the plot."
    HELP_PRICE_VS_SIMILAR = (
        "help.price_vs_similar",
        "How far the price per m² is above or below the median of similar homes, in percent.",
    )
    HELP_PRICE_VS_POSTCODE = (
        "help.price_vs_postcode",
        "How far the price per m² is above or below the median of homes of the same kind in the "
        "postcode, in percent.",
    )
    HELP_OWNER_COST = (
        "help.owner_cost",
        "The monthly owner cost (ejerudgift): what the listing states, or our estimate when it states none.",
    )
    HELP_ASSOCIATION_FEE = (
        "help.association_fee",
        "The monthly fee to the association, which is part of the owner cost.",
    )
    HELP_MONTHLY_COST = (
        "help.monthly_cost",
        "What the home costs each month: loan payment, owner cost, maintenance and heating, in kroner.",
    )
    HELP_LOAN = (
        "help.loan",
        "The loan that the price and the purchase costs need, minus your cash, in kroner.",
    )
    HELP_MAINTENANCE = (
        "help.maintenance",
        "What the home needs for upkeep each month, estimated from its age and its parts, in kroner.",
    )
    HELP_HEATING_COST = (
        "help.heating_cost",
        "What the heating of the home costs each month, estimated from its size, its energy label and "
        "its heating, in kroner.",
    )
    HELP_DAYS_ON_MARKET = "help.days_on_market", "How many days the home has been for sale."
    HELP_LIVING_AREA = "help.living_area", "The living area of the home, in m²."
    HELP_PLOT_SIZE = "help.plot_size", "The size of the plot, in m²."
    HELP_IS_FOR_ALL_YEAR = (
        "help.is_for_all_year",
        "Which kind of home the plot is for: all year or a holiday home.",
    )
    HELP_ROOMS = "help.rooms", "How many rooms the home has, as the listing counts them."
    HELP_BATHROOMS = "help.bathrooms", "How many bathrooms the home has."
    HELP_TOILETS = "help.toilets", "How many toilets the home has."
    HELP_FLOORS = "help.floors", "How many floors the home has."
    HELP_FLOOR = "help.floor", "Which floor the home is on. The ground floor is 0."
    HELP_HAS_LIFT = "help.has_lift", "Whether the building has a lift."
    HELP_HAS_COVERED_PARKING = "help.has_covered_parking", "Whether the home has a garage or a carport."
    HELP_OWN_RATING = (
        "help.own_rating",
        "The average of your own ratings of the home: 2 for yes, 1 for maybe, 0 for no.",
    )
    HELP_GARAGE_AREA = "help.garage_area", "The area of the garages of the home, in m²."
    HELP_CARPORT_AREA = "help.carport_area", "The area of the carports of the home, in m²."
    HELP_COVERED_PARKING_AREA = (
        "help.covered_parking_area",
        "The area of all garages and carports together, in m².",
    )
    HELP_BUILD_YEAR = "help.build_year", "The year in which the home was built."
    HELP_REBUILT_YEAR = (
        "help.rebuilt_year",
        "The year in which the home was rebuilt or extended, when it states one.",
    )
    HELP_ENERGY_LABEL = "help.energy_label", "The energy label of the home, from A2020 to G."
    HELP_HEATING = "help.heating", "What heats the home."
    HELP_ROOF = "help.roof", "What covers the roof of the building."
    HELP_BASEMENT_AREA = "help.basement_area", "The area of the basement, in m²."
    HELP_ROAD_NOISE = "help.road_noise", "How much noise the road makes in the daytime, in dB."
    HELP_LAKE_ON_PLOT = "help.lake_on_plot", "Whether a lake or a pond lies on the plot."
    HELP_LAKE_NEARBY = "help.lake_nearby", "Whether a lake or a pond lies within 100 m of the home."
    HELP_STREAM_ON_PLOT = "help.stream_on_plot", "Whether a stream runs through the plot."
    HELP_STREAM_NEARBY = "help.stream_nearby", "Whether a stream runs within 100 m of the home."
    HELP_NATURE_SHARE = "help.nature_share", "How much of the plot is protected nature, in percent."
    HELP_NATURE_NEARBY = (
        "help.nature_nearby",
        "Whether protected nature lies on the plot or within 100 m of it.",
    )
    HELP_WEEKLY_TRAVEL = (
        "help.weekly_travel",
        "The minutes that your household travels in a week, over all trips.",
    )
    HELP_LONGEST_TRIP = "help.longest_trip", "How many minutes the longest trip takes."
    HELP_SHOP_DISTANCE = "help.shop_distance", "How far the nearest supermarket is, in km."
    HELP_SCHOOL_DISTANCE = "help.school_distance", "How far the nearest school is, in km."
    HELP_DAYCARE_DISTANCE = "help.daycare_distance", "How far the nearest daycare is, in km."
    HELP_STATION_DISTANCE = "help.station_distance", "How far the nearest station is, in km."
    HELP_PARK_DISTANCE = "help.park_distance", "How far the nearest park is, in km."
    HELP_FOREST_DISTANCE = "help.forest_distance", "How far the nearest forest is, in km."
    HELP_COAST_DISTANCE = "help.coast_distance", "How far the coast is, in km."
    HELP_LAKE_DISTANCE = "help.lake_distance", "How far the nearest lake is, in km."
    HELP_CONDITION = "help.condition", "How the whole home looks, from what the text and the photos show."
    HELP_ROOF_YEAR = "help.roof_year", "The year in which the roof was replaced or fully renovated."
    HELP_WINDOWS_YEAR = "help.windows_year", "The year in which the windows were replaced."
    HELP_KITCHEN_YEAR = "help.kitchen_year", "The year in which the kitchen was renewed."
    HELP_BATHROOM_YEAR = "help.bathroom_year", "The year in which the bathroom was renewed."
    HELP_BEDROOMS = "help.bedrooms", "How many bedrooms the home has."
    HELP_HOME_OFFICE = "help.home_office", "Whether the home has a room for an office."
    HELP_GUEST_ROOM = "help.guest_room", "Whether the home has a room for guests."
    HELP_OPEN_KITCHEN = "help.open_kitchen", "Whether the kitchen is open to the living room."
    HELP_UTILITY_ROOM = "help.utility_room", "Whether the home has a utility room (bryggers)."
    HELP_ON_ONE_FLOOR = "help.on_one_floor", "Whether all rooms of the home are on one floor."
    HELP_GARDEN_DIRECTION = "help.garden_direction", "Which way the garden or its terrace faces."
    HELP_PRIVATE_GARDEN = "help.private_garden", "Whether others cannot look into the garden."
    HELP_UNUSED_ATTIC = "help.unused_attic", "Whether the home has an attic that you could make into a room."
    HELP_VIEW = "help.view", "What the home looks out on."
    HELP_BALCONY = "help.balcony", "Whether the home has a balcony or a terrace of its own."
    HELP_BALCONY_DIRECTION = "help.balcony_direction", "Which way the balcony faces."
    HELP_WITHOUT_LIABILITY = "help.without_liability", "Whether the seller takes no liability for faults."
    HELP_GARAGE_PLACEMENT = "help.garage_placement", "Where the garage or the carport of the home stands."
    HELP_KITCHEN_STATE = "help.kitchen_state", "How the kitchen looks."
    HELP_BATHROOM_STATE = "help.bathroom_state", "How the bathroom looks. With several, the worst one."
    HELP_FLOOR_COVERING = "help.floor_covering", "What covers most floors of the rooms."
    HELP_FINISH = "help.finish", "The quality of the materials and the work."
    HELP_ROOF_STATE = "help.roof_state", "How the covering of the roof looks."
    HELP_DAYLIGHT = "help.daylight", "How much daylight the living rooms get."
    HELP_BEDROOM_LAYOUT = "help.bedroom_layout", "Where the bedrooms are."
    HELP_ELECTRICAL_STATE = (
        "help.electrical_state",
        "What the electrical report says about the installations: a risk of fire or shock, remarks, or none.",
    )

    # The rest of what the page shows about a field: its source, and whether it is an estimate.
    HELP_SOURCE_LISTING = "help.source_listing", "The listing states it."
    HELP_SOURCE_CALCULATION = "help.source_calculation", "Boligradar calculates it."
    HELP_SOURCE_BUILDINGS = "help.source_buildings", "From the building register (BBR)."
    HELP_SOURCE_NOISE = "help.source_noise", "From the noise map."
    HELP_SOURCE_NATURE = "help.source_nature", "From the register of protected nature (§ 3)."
    HELP_SOURCE_WATER = "help.source_water", "From the map of lakes and streams."
    HELP_ESTIMATE = "help.estimate", "It is an estimate."
    HELP_OWN = "help.own", "Your own question: {}"

    # What the user must know to read the value of a field.
    NOTE_IS_FOR_ALL_YEAR = "note.is_for_all_year", "No means a plot for a holiday home."
    NOTE_ROAD_NOISE = (
        "note.road_noise",
        "The noise map has steps of 5 dB, and the number is where a step starts. 50 means below 55.",
    )
    NOTE_NATURE_SHARE = (
        "note.nature_share",
        "Lakes, bogs, meadows, heaths and grassland. To change them, you need a permit. From the register "
        "of protected nature (§ 3), which can lack a small pond or a ditch.",
    )
    NOTE_NATURE_NEARBY = (
        "note.nature_nearby",
        "A lake, stream, bog, meadow, heath or grassland on the plot or within 100 m of it. From the "
        "register of protected nature (§ 3), which can lack a small pond or a ditch.",
    )
    NOTE_LAKE_ON_PLOT = (
        "note.lake_on_plot",
        "Protected or not. A small garden pond is often missing on the map. A model also looks for it in "
        "the text and the photos, which is less certain.",
    )
    NOTE_LAKE_NEARBY = (
        "note.lake_nearby",
        "Protected or not. A small garden pond is often missing on the map.",
    )
    NOTE_STREAM_ON_PLOT = (
        "note.stream_on_plot",
        "Protected or not, and not in a pipe. One at the edge of the plot is on the plot. A model also "
        "looks for it in the text and the photos, which is less certain.",
    )
    NOTE_STREAM_NEARBY = (
        "note.stream_nearby",
        "Protected or not, and not in a pipe. One at the edge of the plot is on the plot.",
    )
    NOTE_PRICE_VS_SIMILAR = (
        "note.price_vs_similar",
        "The price per m² beside homes of the same type, with a size within {}, and within {} km.",
    )
    NOTE_PRICE_VS_POSTCODE = (
        "note.price_vs_postcode",
        "The price per m² beside all homes of the same type in the postcode. Houses and terraced houses "
        "are compared with each other.",
    )
    NOTE_WEEKLY_TRAVEL = (
        "note.weekly_travel",
        "All trips of the search, for all people together. Two adults in one car count twice. Times by "
        "car are without queues.",
    )
    NOTE_LONGEST_TRIP = "note.longest_trip", "The longest trip of the search, one time."
    NOTE_DISTANCE_WALK = (
        "note.distance_walk",
        "The way on foot to the nearest, from OpenStreetMap. Volunteers make it, so a place can be "
        "missing or closed.",
    )
    NOTE_DISTANCE_STRAIGHT = (
        "note.distance_straight",
        "In a straight line to its edge, from OpenStreetMap. Volunteers make it, so a place can be "
        "missing or closed.",
    )
    NOTE_DISTANCE_LAKE = (
        "note.distance_lake",
        "In a straight line to its edge, from OpenStreetMap. A lake counts from 1 hectare. Volunteers "
        "make it, so a place can be missing or closed.",
    )
    NOTE_FROM_TEXT = (
        "note.from_text",
        "A model reads this in the text of the listing, so it can be wrong.",
    )
    NOTE_FROM_PHOTOS = (
        "note.from_photos",
        "A model sees this in the photos of the listing. That is less certain than a text.",
    )
    NOTE_OWN_QUESTION = (
        "note.own_question",
        "{} A model reads this in the text of the listing, so it can be wrong.",
    )
    NOTE_GARAGE_PLACEMENT = (
        "note.garage_placement",
        "Where the garage or the carport of the home stands. A model sees this in the photos of the "
        "listing. That is less certain than a text.",
    )
    NOTE_KITCHEN_STATE = (
        "note.kitchen_state",
        "How the kitchen looks. A model sees this in the photos of the listing. That is less certain than "
        "a text.",
    )
    NOTE_BATHROOM_STATE = (
        "note.bathroom_state",
        "How the bathroom looks. With several, the worst one. A model sees this in the photos of the "
        "listing. That is less certain than a text.",
    )
    NOTE_FLOOR_COVERING = (
        "note.floor_covering",
        "What covers most floors of the living rooms and bedrooms. Kitchens, bathrooms, basements and "
        "loose rugs do not count. A model sees this in the photos of the listing. That is less certain "
        "than a text.",
    )
    NOTE_FINISH = (
        "note.finish",
        "The quality of the materials and the work in the kitchen, the bathrooms and the rooms together. "
        "A model sees this in the photos of the listing. That is less certain than a text.",
    )
    NOTE_ROOF_STATE = (
        "note.roof_state",
        "How the covering of the roof looks. A model sees this in the photos of the listing. That is "
        "less certain than a text.",
    )
    NOTE_DAYLIGHT = (
        "note.daylight",
        "How much daylight the living rooms get. A model sees this in the photos of the listing. That "
        "is less certain than a text.",
    )
    NOTE_BEDROOM_LAYOUT = (
        "note.bedroom_layout",
        "Where the bedrooms are. A model sees this in the photos of the listing. That is less certain "
        "than a text.",
    )
    NOTE_ELECTRICAL_STATE = (
        "note.electrical_state",
        "Only the electrical report can state it. Add the electrical report to the home.",
    )

    # How often a model is right about a fact.
    ACCURACY_NOT_MEASURED = "accuracy.not_measured", "not measured"
    ACCURACY_HOME = (
        "accuracy.home",
        "right in {} of {} homes where the sources state it, invented in {}",
    )
    ACCURACY_HOME_TOO_FEW = (
        "accuracy.home_too_few",
        "too few to tell: right in {} of {} homes where the sources state it, invented in {}",
    )

    # What a fact rests on, and when the sources disagree.
    EVIDENCE_IN_REPORT = "evidence.in_report", "Also in the {} report, page {}"
    READING_SOURCES_DISAGREE = "reading.sources_disagree", "the sources disagree"

    # Why a value is unknown. It claims no more than we know.
    REASON_NOT_RATED = "reason.not_rated", "not rated"
    # The values are the keys of the fields that the calculation lacks. The page writes their names and
    # their own reasons around them.
    REASON_NEEDS = "reason.needs", "needs {}"
    REASON_CANNOT_ESTIMATE = "reason.cannot_estimate", "we cannot estimate it"
    REASON_NOT_READ_YET = "reason.not_read_yet", "not read yet"
    REASON_NOT_FOUND = "reason.not_found", "not found"
    REASON_COULD_NOT_BE_READ = "reason.could_not_be_read", "could not be read"
    REASON_NOT_CHECKED_YET = "reason.not_checked_yet", "not checked yet"
    REASON_NOT_IN_REGISTER = "reason.not_in_register", "not in the register"
    REASON_NOT_MAPPED_HERE = "reason.not_mapped_here", "not mapped here"
    REASON_PLOT_NOT_IN_REGISTER = "reason.plot_not_in_register", "its plot is not in the register"
    REASON_NO_HOUSE_YET = "reason.no_house_yet", "the plot has no house yet"
    REASON_HEATING_USE = "reason.heating_use", "it depends on how much you use the home"
    REASON_MONTHLY_HEATING_USE = (
        "reason.monthly_heating_use",
        "heating: it depends on how much you use the home",
    )
    REASON_PLOT_USE_UNKNOWN = (
        "reason.plot_use_unknown",
        "we do not know whether the plot is for a home all year",
    )
    REASON_NOT_ON_MAP = (
        "reason.not_on_map",
        'your copy of the roads has none. Get them again under "Places and trips" in the search',
    )
    REASON_NO_WAY = "reason.no_way", "we found no way to one"
    REASON_NO_NETWORK = "reason.no_network", "the road network is not on this computer"
    REASON_NO_POSITION = "reason.no_position", "we do not know where the home is"
    REASON_BEING_CALCULATED = "reason.being_calculated", "being calculated"
    REASON_CALCULATION_FAILED = "reason.calculation_failed", "it could not be calculated"
    REASON_NO_TIMETABLES = (
        "reason.no_timetables",
        "public transport needs the timetables, which are not on this computer",
    )
    REASON_NO_SCHOOL_ON_MAP = (
        "reason.no_school_on_map",
        "we could not find the school of the district on the map, for {}",
    )
    REASON_NO_WAY_TO = "reason.no_way_to", "we found no way to {}"
    REASON_NO_ROUTE = "reason.no_route", "there is no route for {}"
    REASON_TOO_FEW_SIMILAR = (
        "reason.too_few_similar",
        "too few similar homes nearby to compare ({})",
    )
    REASON_TOO_FEW_APARTMENTS = (
        "reason.too_few_apartments",
        "too few apartments in {} to compare ({})",
    )
    REASON_TOO_FEW_HOMES = "reason.too_few_homes", "too few homes in {} to compare ({})"

    # Why we do not know a fact that only a text, a photo or a report can state.
    REASON_REJECTED = "reason.rejected", "you rejected what the model read"
    REASON_NONE_OF_THE_PHOTOS = (
        "reason.none_of_the_photos",
        "none of the photos that we could get shows it",
    )
    REASON_NO_PHOTO_SHOWS = "reason.no_photo_shows", "no photo shows it"
    REASON_NO_REAL_QUOTE = "reason.no_real_quote", "the model gave no real quote"
    REASON_TEXT_CHANGED = (
        "reason.text_changed",
        "the texts or the photos have changed since the model read them",
    )
    REASON_NOT_IN_TEXT = "reason.not_in_text", "not in the texts or the photos"
    REASON_TEXT_NOT_READ = "reason.text_not_read", "the home is not read yet"
    REASON_NO_TEXT = "reason.no_text", "no text and no photo to read"
    REASON_NO_ELECTRICAL_REPORT = (
        "reason.no_electrical_report",
        "no electrical report that we have read. Add the electrical report to the home",
    )
    REASON_PAGE_NOT_READ = "reason.page_not_read", "a page of the electrical report is not read"

    # Red flags: warnings that good points elsewhere must not hide.
    FLAG_REMARKS = "flag.remarks", "Serious remarks"
    FLAG_REMARKS_CONDITION = (
        "flag.remarks_condition",
        "The condition report has {} of the most serious grade: {}.",
    )
    FLAG_REMARKS_ELECTRICAL = (
        "flag.remarks_electrical",
        "The electrical report has {} of the most serious grade: {}.",
    )
    FLAG_ASBESTOS = "flag.asbestos", "Asbestos in the roof?"
    FLAG_ASBESTOS_REASON = (
        "flag.asbestos_reason",
        "The building register gives the roof a material that can contain asbestos. Such a roof is costly "
        "to replace.",
    )
    FLAG_FLOOD = "flag.flood", "Flood risk"
    FLAG_FLOOD_REASON = (
        "flag.flood_reason",
        "The municipality has marked this place, because it can be flooded.",
    )
    FLAG_EROSION = "flag.erosion", "Erosion risk"
    FLAG_EROSION_REASON = (
        "flag.erosion_reason",
        "The municipality has marked this place, because the sea can take land.",
    )
    FLAG_HOLLOW = "flag.hollow", "Rain can collect"
    FLAG_HOLLOW_REASON = (
        "flag.hollow_reason",
        "The home is in or beside a hollow of up to {} cm deep. {} mm of rain fills it.",
    )
    FLAG_SOIL_DOCUMENTED = "flag.soil_documented", "Contaminated soil"
    FLAG_SOIL_DOCUMENTED_REASON = (
        "flag.soil_documented_reason",
        "The region has documented contamination on this land (V2).",
    )
    FLAG_SOIL_SUSPECTED = "flag.soil_suspected", "Contaminated soil?"
    FLAG_SOIL_SUSPECTED_REASON = (
        "flag.soil_suspected_reason",
        "The region has a reason to suspect contamination on this land (V1).",
    )
    FLAG_NOISE = "flag.noise", "Heavy noise"
    FLAG_NOISE_ROADS = (
        "flag.noise_roads",
        "The noise from roads is at least {} dB over a day. The limit for homes is {} dB.",
    )
    FLAG_NOISE_RAILWAYS = (
        "flag.noise_railways",
        "The noise from railways is at least {} dB over a day. The limit for homes is {} dB.",
    )
    FLAG_NOISE_AIRPORT = (
        "flag.noise_airport",
        "The noise from an airport is at least {} dB over a day. The limit for homes is {} dB.",
    )

    # What no amount of the costs can say. The label names the subject, the text says the rest.
    REMARK_FEE = "remark.fee", "Fee to the association (fællesudgifter)"
    REMARK_FEE_NOT_STATED = (
        "remark.fee_not_stated",
        "By law the owner cost includes it, without heat, water and other consumption. The listing does "
        "not state the fee on its own, so we cannot check it.",
    )
    REMARK_FEE_HIGHER = (
        "remark.fee_higher",
        "By law the owner cost includes it, without heat, water and other consumption. But the fee is "
        "higher than the owner cost, so the real cost is probably higher.",
    )
    REMARK_FEE_COUNTED = (
        "remark.fee_counted",
        "By law the owner cost includes it, without heat, water and other consumption. We do not add the "
        "fee a second time.",
    )
    REMARK_LOAN = "remark.loan", "Loan of the association (fælleslån)"
    REMARK_LOAN_NOT_COUNTED = (
        "remark.loan_not_counted",
        "Not counted here, because the listing only writes about it. The payments can be a part of the "
        "owner cost. Your share of the debt can come on top of the price. Ask the agent.",
    )
    REMARK_LOAN_NOT_KNOWN = (
        "remark.loan_not_known",
        "Not known. We found nothing about a loan, and that does not mean none. The payments can be a "
        "part of the owner cost. Your share of the debt can come on top of the price. Ask the agent.",
    )
    REMARK_HOLIDAY_USE = "remark.holiday_use", "Use of a holiday home"
    REMARK_HOLIDAY_USE_TEXT = (
        "remark.holiday_use_text",
        "You may live there from March to October, and in winter for weekends and short stays only. A "
        "pensioner who has owned it for one year may normally live there all year. Ask the municipality "
        "about other cases.",
    )
    REMARK_HOLIDAY_HEATING = "remark.holiday_heating", "Heating of a holiday home"
    REMARK_HOLIDAY_HEATING_TEXT = (
        "remark.holiday_heating_text",
        "Not counted here, because it depends on how much you use the home. Ask to see the seller's bills.",
    )
    REMARK_SHARE_LOAN = "remark.share_loan", "Loan for a share"
    REMARK_SHARE_LOAN_TEXT = (
        "remark.share_loan_text",
        "You buy a share in an association, and cannot mortgage it. So the whole loan is a bank loan, "
        "at the bank rate of the settings. The rate can differ much from one association to another. Ask "
        "the bank.",
    )
    REMARK_SHARE_QUESTIONS = "remark.share_questions", "Ask about the share"
    REMARK_SHARE_QUESTIONS_TEXT = (
        "remark.share_questions_text",
        "The law sets a highest price for it, and you can be liable for a part of the debt of the "
        "association. Ask the agent for both in writing. Ask the bank whether any tax on the purchase "
        "comes on top.",
    )
    REMARK_NO_BUILDING = "remark.no_building", "A plot without a building"
    REMARK_NO_BUILDING_TEXT = (
        "remark.no_building_text",
        "The price and the monthly cost hold no house, no soil test, and no connection to water, sewer "
        "and power. Ask the agent what the seller has paid for.",
    )
    REMARK_DEBT = "remark.debt", "Net debt of the association"
    REMARK_DEBT_NOT_KNOWN = (
        "remark.debt_not_known",
        "Not known, because the listing does not state the technical price. The fee pays for it, so we "
        "do not add it to your loan.",
    )
    REMARK_DEBT_LOWER = (
        "remark.debt_lower",
        "Not known, because the technical price is lower than the price. Ask the agent. The fee pays "
        "for it, so we do not add it to your loan.",
    )
    REMARK_DEBT_PART = (
        "remark.debt_part",
        "Your part of it is {} kr. That is its debt without its cash and other current assets. The "
        "technical price is the price and this part together. The fee pays for it, so we do not add it "
        "to your loan. Ask for the accounts, and whether the interest of its loans can rise.",
    )
    REMARK_BUILD = "remark.build", "What you may build"
    REMARK_BUILD_ALL_YEAR = (
        "remark.build_all_year",
        "The plot is for a home to live in all year. The local plan and the municipality decide the rest.",
    )
    REMARK_BUILD_HOLIDAY = (
        "remark.build_holiday",
        "The plot is for a holiday home, so you may not live there all year. The local plan and the "
        "municipality decide the rest.",
    )
    REMARK_BUILD_UNKNOWN = (
        "remark.build_unknown",
        "The listing does not say whether the plot is for a holiday home or for a home all year. The "
        "local plan and the municipality decide the rest.",
    )
    REMARK_OWNER_COST_BESIDE = (
        "remark.owner_cost_beside",
        "Owner cost (ejerudgift) beside our estimate",
    )
    REMARK_GAP_LESS = (
        "remark.gap_less",
        "The listing states about {} kr. a month less than our estimate. The owner can have a tax "
        "discount that ends with the sale. Ask the agent whether the taxes are those of a new owner.",
    )
    REMARK_GAP_MORE = (
        "remark.gap_more",
        "The listing states about {} kr. a month more than our estimate. There can be a fee to an "
        "association of owners, or a loan in it. Ask the agent.",
    )

    # The parts of the monthly cost, and the lines that an estimate consists of.
    PART_LOAN_AFTER_TAX = "part.loan_after_tax", "Loan after tax"
    PART_OWNER_COST = "part.owner_cost", "Owner cost (ejerudgift)"
    PART_FEE = "part.fee", "Fee to the association (boligydelse)"
    PART_MAINTENANCE = "part.maintenance", "Maintenance"
    PART_HEATING = "part.heating", "Heating"
    PART_HOUSE_TO_BUILD = "part.house_to_build", "The house to build"
    PART_LAWYER = "part.lawyer", "Lawyer"
    PART_DEED = "part.deed", "Registration of the deed"
    PART_SURVEY = "part.survey", "Survey"
    PART_LOANS = "part.loans", "Registration of the loans"
    PART_LOAN_FEES = "part.loan_fees", "Loan fees"
    PART_TRADING = "part.trading", "Trading of the bonds"
    LINE_UPKEEP = "line.upkeep", "Upkeep"
    LINE_UPKEEP_HOUSE = "line.upkeep_house", "{} kr. per m² for a house of {} m²"
    LINE_UPKEEP_TERRACED = "line.upkeep_terraced", "{} kr. per m² for a terraced house of {} m²"
    LINE_UPKEEP_APARTMENT = "line.upkeep_apartment", "{} kr. per m² for the inside of an apartment of {} m²"
    LINE_UPKEEP_COOPERATIVE = (
        "line.upkeep_cooperative",
        "{} kr. per m² for the inside of a cooperative home of {} m²",
    )
    LINE_AGE = "line.age", "Age"
    LINE_AGE_FOR = "line.age_for", "{} kr. per m² for a home from {}"
    LINE_AGE_ASSUMED = (
        "line.age_assumed",
        "{} kr. per m². The build year is unknown, so we assume {} years",
    )
    LINE_FIXED_FEE = "line.fixed_fee", "Fixed fee"
    LINE_FIXED_FEE_REASON = "line.fixed_fee_reason", "The average of the country"
    LINE_SERVICE = "line.service", "Service"
    LINE_SERVICE_REASON = "line.service_reason", "A typical price"
    LINE_HEATING_LABEL = (
        "line.heating_label",
        "{} kWh per m² in homes with energy label {}, for {} m², at {} kr. per kWh",
    )
    LINE_HEATING_YEAR = (
        "line.heating_year",
        "{} kWh per m² in homes from about {}, because the energy label is unknown, for {} m², at {} kr. "
        "per kWh",
    )
    LINE_HEATING_TYPICAL = (
        "line.heating_typical",
        "{} kWh per m² in a typical home, because the energy label and the build year are unknown, for {} "
        "m², at {} kr. per kWh",
    )
    LINE_VALUE_TAX = "line.value_tax", "Property value tax (ejendomsværdiskat)"
    LINE_VALUE_TAX_REASON = (
        "line.value_tax_reason",
        "{} per mille of 80% of the property value of {} kr.",
    )
    LINE_VALUE_TAX_ABOVE = (
        "line.value_tax_above",
        "{} per mille of 80% of the property value of {} kr. {} per mille of the part above {} kr.",
    )
    LINE_LAND_TAX = "line.land_tax", "Land tax (grundskyld)"
    LINE_LAND_TAX_REASON = (
        "line.land_tax_reason",
        "{} per mille of 80% of the land value of {} kr. That is the rate of the municipality for {}.",
    )
    LINE_INSURANCE = "line.insurance", "House insurance"
    LINE_INSURANCE_REASON = "line.insurance_reason", "A typical price, from the settings"
    LINE_OTHER_FIXED = "line.other_fixed", "Refuse and other fixed costs"
    LINE_OTHER_FIXED_REASON = "line.other_fixed_reason", "A typical amount, from the settings"

    # Documents that the user adds, and what a model found in them.
    DOC_CONDITION = "doc.condition", "Condition report"
    DOC_ELECTRICAL = "doc.electrical", "Electrical report"
    DOC_PLAN = "doc.plan", "Local plan"
    DOC_ASSOCIATION = "doc.association", "Papers of the association or the sale"
    DOC_ENERGY = "doc.energy", "Energy label report"
    DOC_ADVICE_TECHNICAL = "doc.advice_technical", "technical"
    DOC_ADVICE_LEGAL = "doc.advice_legal", "legal"
    GRADE_CONDITION_RED = "grade.condition_red", "Red: critical"
    GRADE_CONDITION_YELLOW = "grade.condition_yellow", "Yellow: serious"
    GRADE_CONDITION_BLACK = "grade.condition_black", "Black: possible damage"
    GRADE_CONDITION_GREY = "grade.condition_grey", "Grey: less serious"
    GRADE_CONDITION_K3 = "grade.condition_k3", "K3: critical"
    GRADE_CONDITION_K2 = "grade.condition_k2", "K2: serious"
    GRADE_CONDITION_UN = "grade.condition_un", "UN: look into it"
    GRADE_CONDITION_K1 = "grade.condition_k1", "K1: less serious"
    GRADE_CONDITION_K0 = "grade.condition_k0", "K0: only looks"
    GRADE_ELECTRICAL_FIRE = "grade.electrical_fire", "Red: risk of fire"
    GRADE_ELECTRICAL_SHOCK = "grade.electrical_shock", "Yellow: risk of a shock"
    GRADE_ELECTRICAL_EXAMINE = "grade.electrical_examine", "Black: look into it"
    GRADE_ELECTRICAL_UNLAWFUL = "grade.electrical_unlawful", "Black: unlawful"
    GRADE_ELECTRICAL_K3 = "grade.electrical_k3", "K3: critical"
    GRADE_ELECTRICAL_K2 = "grade.electrical_k2", "K2: serious"
    GRADE_ELECTRICAL_K1 = "grade.electrical_k1", "K1: less serious"

    # The folder of reports, and the window that chooses it.
    REPORTS_FOLDER_MADE = (
        "reports.folder_made",
        "The folder was not there, so Boligradar made it",
    )
    REPORTS_PICKER_FAILED = "reports.picker_failed", "the folder window failed: {}"

    # What the text of a listing says about one garage or carport.
    PARKING_NAMED = "parking.named", "Named"
    PARKING_CARS = "parking.cars", "Cars"
    PARKING_PLACE = "parking.place", "Place"
    PARKING_CHARGER = "parking.charger", "Charger for a car"

    # A home whose place we do not know keeps this mark.
    MARK_PLACE = "mark.place", "Place"

    # What the API refuses, and what the tools of the model cannot do.
    ERROR_NO_SUCH_HOME = "error.no_such_home", "There is no such home."
    ERROR_NO_SUCH_SEARCH = "error.no_such_search", "There is no such search."
    ERROR_NO_SUCH_TAG = "error.no_such_tag", "There is no such tag."
    ERROR_NO_SUCH_HOME_OR_TAG = "error.no_such_home_or_tag", "There is no such home or tag."
    ERROR_NO_SUCH_HOME_OR_PLACE = "error.no_such_home_or_place", "There is no such home or place."
    ERROR_NO_SUCH_ASSESSMENT = "error.no_such_assessment", "There is no such assessment."
    ERROR_NO_SUCH_DOCUMENT = "error.no_such_document", "There is no such document."
    ERROR_NO_SUCH_HOME_OR_FACT = "error.no_such_home_or_fact", "There is no such home, or no such fact."
    ERROR_NO_SUCH_PHOTO = "error.no_such_photo", "There is no such photo."
    ERROR_NO_SUCH_KEY = "error.no_such_key", "There is no such key."
    ERROR_NO_SUCH_ENDPOINT = "error.no_such_endpoint", "There is no such endpoint."
    ERROR_NO_SUCH_VIEWING = "error.no_such_viewing", "Nobody has prepared a viewing of this home."
    ERROR_SEARCH_CANNOT_BE_USED = "error.search_cannot_be_used", "This search cannot be used: {}."
    ERROR_CANNOT_GROUP = "error.cannot_group", "These homes cannot be grouped: {}."
    ERROR_LISTING_CHANGED = "error.listing_changed", "The listing has changed. Load this page again."
    ERROR_LABEL_MUST_FIT = (
        "error.label_must_fit",
        "The label must say something about each fact, and about no other.",
    )
    ERROR_FACT_VALUE = "error.fact_value", "{} cannot have this value."
    ERROR_FILE_TOO_LARGE = "error.file_too_large", "The file is larger than 60 MB."
    ERROR_OTHER_ACCOUNT = (
        "error.other_account",
        "The program uses another account now. Look at it, and decide again.",
    )
    ERROR_MODEL_OFF = "error.model_off", "The model is off. Switch it on under Model."
    ERROR_ACCOUNT_GONE = "error.account_gone", "This account is no longer on this computer."
    ERROR_MODEL_MISSING = "error.model_missing", "This account does not have that model."
    ERROR_ALREADY_ASK = "error.already_ask", "You already ask this, as {}."
    ERROR_NAME_TAKEN = "error.name_taken", "There is already a value with the name {}."
    ERROR_MOST_QUESTIONS = "error.most_questions", "You can ask at most {} questions. Remove one first."
    ERROR_PLACE_UNAVAILABLE = "error.place_unavailable", "{} You can choose the place on the map."
    ERROR_ADDRESS_UNKNOWN = (
        "error.address_unknown",
        "The address register does not know this address. Check the number and the postcode, or choose "
        "the place on the map.",
    )
    ERROR_TOUCHES_NO_POSTCODE = "error.touches_no_postcode", "The drawing touches no Danish postcode."
    ERROR_NO_MAP = "error.no_map", "This map is not on this computer."
    ERROR_KEY_UNREADABLE = (
        "error.key_unreadable",
        "This does not look like a key. Copy it again, without other text.",
    )
    ERROR_KEY_FUTURE = "error.key_future", "The day when the key was made is in the future."
    ERROR_NO_NEW_KEY = "error.no_new_key", "There is no new key."
    ERROR_TAG_FAVOURITE_CHANGE = "error.tag_favourite_change", "The favourite cannot change."
    ERROR_TAG_FAVOURITE_DELETE = "error.tag_favourite_delete", "The favourite cannot be deleted."
    ERROR_TAG_NEEDS_NAME = "error.tag_needs_name", "A tag needs a name."
    ERROR_TAG_LONGEST = "error.tag_longest", "A tag has at most {} characters."
    ERROR_TAG_TAKEN = "error.tag_taken", 'A tag with the name "{}" exists.'
    ERROR_PHOTOS_OTHER = (
        "error.photos_other",
        "Boligradar gets other photos now. Try again later.",
    )
    ERROR_PHOTOS_PROBLEM = "error.photos_problem", "We could not get the photos: {}."
    ERROR_PHOTOS_GONE = "error.photos_gone", "Some of the labelled photos are gone."
    ERROR_NO_SUCH_PAGE = "error.no_such_page", "The document has no such page."
    ERROR_FILE_GONE = "error.file_gone", "The file is gone. Remove the document, and add it again."
    ERROR_NOT_A_PDF = (
        "error.not_a_pdf",
        "This is no PDF file that we can open. It can also have a password.",
    )
    ERROR_BROKEN_PAGE = "error.broken_page", "A page of this PDF file is broken."
    ERROR_ALREADY_PREPARING = (
        "error.already_preparing",
        "The model already prepares the viewing of this home.",
    )
    ERROR_BUSY = "error.busy", "The model still answers your last question here."
    ERROR_FILE_GONE_FROM_FOLDER = "error.file_gone_from_folder", "{} is gone from the folder."
    ERROR_NOT_WAITING = "error.not_waiting", "This file no longer waits."
    ERROR_READING_FAULT = "error.reading_fault", "The home could not be read because of a fault: {}"
    ERROR_DOCUMENT_FAULT = "error.document_fault", "The document could not be read because of a fault: {}"
    ERROR_QUESTION_FAULT = "error.question_fault", "The question got no answer because of a fault: {}"
    ERROR_STOPPED_FAULT = "error.stopped_fault", "It stopped because of a fault: {}"
    ERROR_COLLECTING_FAULT = "error.collecting_fault", "Collecting stopped because of a fault: {}"
    ERROR_ADDRESSES_FAULT = "error.addresses_fault", "Looking up addresses stopped because of a fault: {}"
    ERROR_PLACES_FAULT = "error.places_fault", "Checking the places stopped because of a fault: {}"
    ERROR_DOWNLOAD_FAULT = "error.download_fault", "The download stopped because of a fault: {}"
    ERROR_BACKUP_FAULT = "error.backup_fault", "The backup stopped because of a fault: {}"

    # The warnings of a run that collected homes, or why it ended early. The values are numbers, names and
    # error texts, so both languages write them the same. A run stored these before m8-12 grouped them
    # into warnings with a kind, so the page may still read them from a row of that time.
    RUN_STOPPED = "run.stopped", "Boligradar stopped before this run was complete."
    RUN_COULD_NOT_READ = (
        "run.could_not_read",
        "We could not read {} of the homes in the result list: {}.",
    )
    RUN_GONE_UNKNOWN = (
        "run.gone_unknown",
        "No home is marked as gone, because we cannot tell which homes we could not read.",
    )
    RUN_FAR_FEWER = (
        "run.far_fewer",
        "{} showed {} of its homes in {}, and {} last time. "
        "No home is marked as gone, unless the next run shows the same.",
    )
    RUN_NO_PAGE = "run.no_page", "The site of {} has no page for {} of the homes."
    RUN_NO_ANSWER = (
        "run.no_answer",
        "The site of {} gave no usable answer: {}. We could not read {} of the homes.",
    )
    RUN_MAY_LACK = (
        "run.may_lack",
        "{} of the {} homes from {} may lack details, because their own page could not be "
        "read: {}. The first error: {}.",
    )
    RUN_NOT_BY_ADDRESS = (
        "run.not_by_address",
        "We could not look for homes by address on the site of {}: {}.",
    )
    RUN_CHANGED_PARTS = (
        "run.changed_parts",
        "Parts of listing pages look changed, so their facts can be missing: {}.",
    )

    # The details of a warning about a source, by the kind that the warning names. The kind itself
    # travels with the warning, so the page can group them.
    WARN_NO_PAGE = "warn.no_page", "The site of {} has no page for {} homes."
    WARN_SITE_DOWN = "warn.site_down", "The site of {} gave no usable answer: {}."
    WARN_ADDRESS_DOWN = (
        "warn.address_down",
        "We could not look for homes by address on the site of {}: {}.",
    )
    WARN_MAY_LACK = (
        "warn.may_lack",
        "{} of {} homes from {} may lack details, because their own page could not be read. "
        "The first error: {}",
    )
    WARN_CHANGED_PARTS = (
        "warn.changed_parts",
        "On {}, the part {} of the pages looks changed, so its facts can be missing.",
    )
    WARN_UNREAD_LIST = (
        "warn.unread_list",
        "The result list of {} has {} that we could not read: {}.",
    )
    WARN_NOT_GONE = (
        "warn.not_gone",
        "No home is marked as gone, because we cannot tell which homes we could not read.",
    )
    WARN_FEWER = (
        "warn.fewer",
        "{} showed {} homes, and {} last time. No home is marked as gone unless the next run shows the same.",
    )

    # Why work in the background waits.
    REASON_AFTER_COLLECTING = "reason.after_collecting", "It continues after the collection"
    REASON_STOPPED = "reason.stopped", "You stopped it"
    REASON_DAY_LIMIT_HOMES = "reason.day_limit_homes", "The limit of {} homes for today is reached"
    REASON_DAY_LIMIT_DOCUMENTS = (
        "reason.day_limit_documents",
        "The limit of {} documents for today is reached",
    )


class Language(StrEnum):
    """The language of the page, and of all that a model writes for it."""

    ENGLISH = "en"
    DANISH = "da"

    @property
    def name_in_english(self) -> str:
        """For a prompt, which is in English."""
        return "Danish" if self is Language.DANISH else "English"


class IfUnknown(StrEnum):
    FLAG = "flag"  # keep the home, and say what is unknown
    KEEP = "keep"
    EXCLUDE = "exclude"


class PerhapsGone(StrEnum):
    """What a search does with a home that the site of its seller no longer shows, while an index lists it."""

    MARK = "mark"  # show the home, with a mark
    SHOW = "show"
    HIDE = "hide"


class HomeType(StrEnum):
    HOUSE = "house"
    TERRACED_HOUSE = "terraced_house"
    APARTMENT = "apartment"  # an ownership apartment (ejerlejlighed), also one in a villa
    HOLIDAY_HOME = "holiday_home"  # a house that people may not live in all year (fritidsbolig)
    COOPERATIVE_HOME = "cooperative_home"  # a share in an association that owns the homes (andelsbolig)
    PLOT = "plot"  # land for sale without a building

    @property
    def has_building(self) -> bool:
        return self is not HomeType.PLOT

    @property
    def is_shared(self) -> bool:
        """Whether an association has the building and the land, and the owner looks after the inside only."""
        return self in (HomeType.APARTMENT, HomeType.COOPERATIVE_HOME)

    @property
    def has_own_property(self) -> bool:
        """Whether the buyer gets a property with a number and a valuation, and not a share in one."""
        return self is not HomeType.COOPERATIVE_HOME


# The types of a search that names none. A new type never joins a search by itself.
DEFAULT_HOME_TYPES = frozenset({HomeType.HOUSE, HomeType.TERRACED_HOUSE})


class Status(StrEnum):
    FOR_SALE = "for_sale"
    SOLD = "sold"  # the source says "sold"
    GONE = "gone"  # The listing disappeared. This is not the same as sold.


class Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Sentence(Frozen):
    """A text of the page by its key, with the values that fill it.

    The page holds the words of both languages under the key, so a change of language needs no restart,
    and a sentence that was stored keeps no language. `web/src/texts/en.ts` fails its type check when the
    page lacks a key.
    """

    key: TextKey
    values: tuple[str, ...] = ()


def sentence(key: TextKey, *values: str) -> Sentence:
    """A sentence with its values, at its place of use, so that the type check names a wrong key."""
    return Sentence(key=key, values=values)


def unkeyed(text: str) -> Sentence:
    """A text that the page shows as it is, in English: an error that we did not plan, or a sentence that
    was stored before the keys."""
    return Sentence(key=TextKey.RAW, values=(text,))


def in_english(one: Sentence) -> str:
    """The English words of a sentence, for a prompt to a model and for the terminal.

    The page never uses this: it holds its own words in both languages.
    """
    return one.key.english.format(*one.values)


class WarningKind(StrEnum):
    """The kind of a warning about a source, so that the page can group them into notes.

    The page shows one line per kind. The kinds that need the user to act stand out; `NO_PAGE` only
    informs, because the seller's site can be right that the home is gone.
    """

    NO_PAGE = "no_page"  # the site of the seller has no page for a home. Informs.
    CHANGED_PAGE = "changed_page"  # a page of a site could not be read, or a part of it looks changed. Act.
    SITE_DOWN = "site_down"  # a site gave no usable answer, so its pages were not read. Act.
    UNREAD_LIST = (
        "unread_list"  # a result list has entries that we could not read, so homes can be missed. Act.
    )
    FEWER_HOMES = "fewer_homes"  # a source shows far fewer homes than last time. Act.


class SourceWarning(Frozen):
    """A note about one source of the collection, with what it is about.

    The page groups the warnings by kind and by site, counts each home once, and shows one line per
    kind with the details in a fold. `homes` holds each home as "street, postcode", as the page of
    the home shows it.
    """

    kind: WarningKind
    site: str  # the source whose pages or result list the warning is about
    homes: tuple[str, ...] = ()
    note: Sentence  # the details, as a key with its values


def danish(number: Decimal | int) -> str:
    """A number as Danes write it, such as 1.200,5. Both languages of the page keep this format."""
    return f"{number:,}".translate(str.maketrans(",.", ".,"))


class AreaKind(StrEnum):
    POSTCODE = "postcode"
    MUNICIPALITY = "municipality"


class Area(Frozen):
    """The smallest piece of the country that a source can search: one postcode or one municipality."""

    kind: AreaKind
    code: str  # the postcode, or the official municipality code

    def __str__(self) -> str:
        return f"{self.kind}:{self.code}"

    @classmethod
    def parse(cls, text: str) -> Self:
        kind, _, code = text.partition(":")
        return cls(kind=AreaKind(kind), code=code)


class Address(Frozen):
    street: str  # street name with number, floor and door, as the source writes it
    postcode: str
    city: str


class RegisteredAddress(Frozen):
    """An address in the official register."""

    # The register's own ID. For an address with a floor or a door it names that dwelling, and otherwise the
    # house number.
    register_id: str
    municipality: str  # the official code
    latitude: float  # WGS84
    longitude: float
    # Whether it is about a house number. Several apartments can share that one.
    is_house_number: bool = True


class AddressLookup(Frozen):
    """What the address register answered about a home."""

    looked_up: datetime
    found: RegisteredAddress | None  # None when the register has no such address


type Point = tuple[float, float]  # longitude and latitude in WGS84, in the order of GeoJSON
type Polygon = tuple[tuple[Point, ...], ...]  # an outer ring, then the holes in it
type Border = tuple[Polygon, ...]  # several when the area has islands


class PlaceKind(StrEnum):
    """A kind of place that a home can be near."""

    SHOP = "shop"
    SCHOOL = "school"
    DAYCARE = "daycare"
    STATION = "station"
    PARK = "park"
    FOREST = "forest"
    COAST = "coast"
    LAKE = "lake"


# The kinds that a household goes to. The others count for the place of a home only.
type Visited = Literal[PlaceKind.SHOP, PlaceKind.SCHOOL, PlaceKind.DAYCARE, PlaceKind.STATION]
VISITED: tuple[Visited, ...] = get_args(Visited.__value__)
MOST_ON_THE_WAY = 2  # places of a household that share trips
HOME = "home"  # the stop that is the home itself


class StopPlace(Frozen):
    """A place where the household goes: a fixed one, or the closest of a kind."""

    name: Annotated[str, Field(min_length=1, max_length=40)]
    address: str = ""  # what the user typed, for a fixed one
    point: Point | None = None  # for a fixed one
    kind: Visited | None = None  # for an automatic one, which Boligradar chooses for each home
    # Whether an automatic one is the best for the trips, and not the closest to the home.
    on_the_way: bool = False
    # Whether an automatic school is the public school of the district of each home.
    in_district: bool = False

    @model_validator(mode="after")
    def is_fixed_or_automatic(self) -> Self:
        if (self.point is None) == (self.kind is None):
            raise ValueError("a place has a point or a kind, and not both")
        if self.in_district and (self.kind is not PlaceKind.SCHOOL or self.on_the_way):
            raise ValueError("only a school can be that of the district, and then not the best on the way")
        if self.name.casefold() == HOME:
            raise ValueError("the name home is taken")
        return self


class TravelMode(StrEnum):
    AUTO = "auto"  # the bike when the trip is short enough, and otherwise the car
    BIKE = "bike"
    CAR = "car"
    WALK = "walk"
    TRANSIT = "transit"  # public transport, with the walks to and from it


class Trip(Frozen):
    """Something that people do each week. The way back is a trip of its own."""

    name: Annotated[str, Field(min_length=1, max_length=60)]
    people: Annotated[tuple[str, ...], Field(min_length=1)]
    stops: Annotated[tuple[str, ...], Field(min_length=2, max_length=8)]  # names of places, and `HOME`
    times_per_week: Annotated[Number, Field(gt=0, le=50)]
    mode: TravelMode = TravelMode.AUTO
    bike_max_km: Annotated[Number, Field(ge=0)] | None = None  # instead of that of all trips
    arrive_by: time = time(8)  # at the last stop, by public transport, on a normal weekday


class Travel(Frozen):
    """The places and trips of a household."""

    places: tuple[StopPlace, ...] = ()
    trips: tuple[Trip, ...] = ()
    bike_max_km: Annotated[Number, Field(ge=0)] = Decimal(6)  # for the whole trip
    bike_speed: Annotated[Number, Field(ge=8, le=45)] = Decimal(18)  # km/h on a flat road
    car_overhead_min: Annotated[Number, Field(ge=0, le=60)] = Decimal(5)  # to park and walk, for each leg

    @model_validator(mode="after")
    def names_fit(self) -> Self:
        for what, names in (
            ("places", [place.name.casefold() for place in self.places]),
            ("trips", [trip.name.casefold() for trip in self.trips]),
        ):
            if len(set(names)) != len(names):
                raise ValueError(f"two {what} have the same name")
        places = {place.name: place for place in self.places}
        for trip in self.trips:
            for stop in trip.stops:
                if stop != HOME and stop not in places:
                    raise ValueError(f"the trip {trip.name} stops at {stop}, which is not a place")
            if any(one == two for one, two in pairwise(trip.stops)):
                raise ValueError(f"the trip {trip.name} stops twice in a row at the same place")
            if len(set(trip.people)) != len(trip.people):
                raise ValueError(f"the trip {trip.name} names a person twice")
        self._check_choices(places)
        return self

    def _check_choices(self, places: dict[str, StopPlace]) -> None:
        """Places on the way that share a trip depend on each other. Three make too many combinations."""
        groups: list[set[str]] = []
        for trip in self.trips:
            own = {stop for stop in trip.stops if stop != HOME and places[stop].on_the_way}
            for group in [one for one in groups if one & own]:
                groups.remove(group)
                own |= group
            if len(own) > MOST_ON_THE_WAY:
                raise ValueError(
                    f"{', '.join(sorted(own))} depend on each other. At most {MOST_ON_THE_WAY} places on the "
                    "way can share trips, so choose the closest to the home for one of them"
                )
            groups.append(own)


class Position(Frozen):
    """Where a home is."""

    latitude: float  # WGS84
    longitude: float
    source: str | None  # The listing's source. None when the address register gives the position.


class Site(Frozen):
    """A home as the registers about places know it."""

    street: str
    postcode: str
    municipality: str  # the official code
    point: Point  # the point of the address register
    register_id: str  # the ID in the address register
    is_house_number: bool  # whether that ID names a house number, and not one dwelling


class Parcel(Frozen):
    """A piece of land (matrikel)."""

    number: str
    district: str  # ejerlav
    area: Number  # m²


class Property(Frozen):
    """What the cadastre says about the property of a home."""

    number: int | None  # The property number (BFE). None when several dwellings share the address.
    land_number: int  # the number of the property that has the land. It can be another one.
    # False for a condominium, and for a building on the land of another. Then the parcels are not its own.
    has_own_land: bool
    parcels: tuple[Parcel, ...]

    @property
    def plot_size(self) -> Decimal | None:
        """None when the home has no land of its own."""
        return sum((one.area for one in self.parcels), Decimal(0)) or None if self.has_own_land else None


class BuildingKind(StrEnum):
    HOME = "home"
    GARAGE = "garage"
    CARPORT = "carport"
    OUTBUILDING = "outbuilding"
    GREENHOUSE = "greenhouse"
    OPEN_ROOF = "open_roof"
    GARDEN_ROOM = "garden_room"
    OTHER = "other"


class Heating(StrEnum):
    """The main kind of heating. The page shows these texts, and searches store them."""

    DISTRICT = "District heating"
    HEAT_PUMP = "Heat pump"
    GAS = "Gas"
    OIL = "Oil"
    ELECTRIC = "Electric heating"
    SOLID = "Solid fuel"
    OTHER = "Other heating"
    NONE = "No heating"


class Roof(StrEnum):
    """The main material of a roof. The page shows these texts, and searches store them."""

    CLAY = "Clay tiles"
    CONCRETE = "Concrete tiles"
    FELT = "Roofing felt"
    FIBRE_CEMENT = "Fibre cement, can contain asbestos"
    SAFE_FIBRE_CEMENT = "Fibre cement without asbestos"
    METAL = "Metal"
    THATCH = "Thatch"
    GREEN = "Green roof"
    PLASTIC = "Plastic"
    GLASS = "Glass"
    OTHER = "Another material"


class Building(Frozen):
    """One building in the building register. None means "not stated"."""

    kind: BuildingKind
    build_year: int | None
    rebuilt_year: int | None  # the last rebuilding or extension
    area: Number | None  # all floors, without the basement
    living_area: Number | None
    footprint: Number | None  # how much land it covers
    garage: Number | None  # the area of a garage inside it
    carport: Number | None
    floors: int | None
    walls: str | None
    roof: Roof | None
    can_have_asbestos_roof: bool  # False also when the register does not say it
    heating: Heating | None
    extra_heating: str | None


class Unit(Frozen):
    """One dwelling in a building."""

    living_area: Number | None
    rooms: int | None
    bathrooms: int | None
    toilets: int | None


class Buildings(Frozen):
    """What the building register says about a home. All areas are in m²."""

    unit: Unit
    main: Building  # the building with the home. An apartment shares it.
    basement: Number  # of the whole building. 0 when the register has none.
    basement_to_live_in: Number
    used_attic: Number
    others: tuple[Building, ...]  # the other buildings on the home's own land


class SoilStatus(StrEnum):
    """The two levels at which a region registers contaminated land."""

    SUSPECTED = "suspected"  # V1
    DOCUMENTED = "documented"  # V2


class SoilNuance(StrEnum):
    """What documented contamination means for the use of a house and its garden."""

    HARMLESS = "f0"
    HARMLESS_WITH_ADVICE = "f1"
    CAN_HARM = "f2"  # or it needs a closer look


class SoilCase(Frozen):
    """Registered land. One case can have areas of both levels."""

    number: str
    name: str  # often the business that was there
    statuses: tuple[SoilStatus, ...]
    nuance: SoilNuance | None  # None also when the region has not decided it
    distance: Number  # metres from the door to the nearest area. 0 is at the door.
    on_plot: bool


class Soil(Frozen):
    cases: tuple[SoilCase, ...]  # on the plot and near it, the nearest first
    near: int  # what "near" means, in metres
    # A municipality can class a whole town as lightly contaminated, without a reason to suspect one plot.
    in_classified_area: bool
    report_url: str | None  # the report of the authorities about the plot


# The noise map starts at this level by day, and goes up in steps of this size, in dB.
FIRST_STEP, STEP = 55, 5


class NoiseLevel(Frozen):
    """The lowest dB of a step of 5 dB. None is below the first step of the map, which is not silence."""

    day: int | None  # the average over a day (Lden), where the evening and the night count more
    night: int | None  # the average of the night (Lnight)
    # The loudest step by day within 50 m of the home. A barrier or a cutting can keep it from the house.
    nearby: int | None


class Noise(Frozen):
    """The noise outside a home. All levels are calculated, and not measured."""

    road: NoiseLevel
    # Outside the largest towns the map has only the large roads. So nothing there says little about noise.
    all_roads_mapped: bool
    rail: NoiseLevel
    airport: NoiseLevel


class SchoolDistrict(Frozen):
    """The public school whose district holds a home, for some grades. The municipality decides it."""

    school: str  # as the municipality names the district, which is mostly the name of the school
    first_grade: str  # as the municipality writes it, such as "0. klasse"
    last_grade: str
    starts_at: int  # the code of the first grade, which orders the districts of one place


class SchoolDistricts(Frozen):
    """The school districts that hold a home, the youngest grades first. Empty when it is in none."""

    districts: tuple[SchoolDistrict, ...]


class Valuation(Frozen):
    """The newest public valuation of a home, and the rate that its municipality takes of the land."""

    year: int  # the year whose prices it has
    property_value: Number
    land_value: Number
    is_from_old_system: (
        bool  # from before the reform, so that it says little about value and nothing about tax
    )
    is_indexed: bool  # an older valuation, moved to the prices of `year`
    has_own_land: bool  # False for an apartment, and for a house on the land of another
    land_tax_rate: Number  # per mille
    tax_year: int  # the year of that rate


class PriceIndex(Frozen):
    """The price level around a home by quarter, such as "2015K3". Only a ratio of two has a meaning."""

    houses: dict[str, Number]  # terraced houses too
    apartments: dict[str, Number]
    holiday_homes: dict[str, Number] = {}

    def of(self, home_type: HomeType) -> dict[str, Number]:
        """Empty for a type whose prices nobody follows."""
        match home_type:
            case HomeType.HOUSE | HomeType.TERRACED_HOUSE:
                return self.houses
            case HomeType.APARTMENT:
                return self.apartments
            case HomeType.HOLIDAY_HOME:
                return self.holiday_homes
            case HomeType.COOPERATIVE_HOME | HomeType.PLOT:
                return {}


class Sale(Frozen):
    """An earlier sale of a home."""

    date: date
    price: Annotated[Number, Field(gt=0)]
    # False for a sale that says little about the value, such as one in the family, or of several properties
    # together. It is shown, and no calculation uses it.
    is_normal: bool = True
    note: str = ""


class PlanRules(Frozen):
    """What a local plan allows, as far as the register has it as numbers. None means "not stated there"."""

    share: Number | None  # bebyggelsesprocent: the most floor area, in percent of the land
    floors: Number | None
    height: Number | None  # metres
    zone: str | None  # "Byzone", "Landzone" or "Sommerhusområde"
    part: str | None = None  # the part with the home, such as "III". The numbers are of that part.
    is_part_unknown: bool = False  # The plan has parts, and the register does not tell which one it is.
    differs_by_use: bool = False  # whether the plan has other numbers for some uses


class LocalPlan(Frozen):
    """A local plan (lokalplan), adopted or proposed."""

    number: str
    name: str
    use: str | None  # what the plan is for, such as "Boligområde"
    since: date | None  # when it came into force, or when the hearing about the proposal started
    until: date | None  # the last day of the hearing about a proposal
    url: str | None  # the document
    rules: PlanRules | None = None  # only for an adopted plan at the home


class Plans(Frozen):
    adopted: tuple[LocalPlan, ...]  # that hold for the home
    proposed: tuple[LocalPlan, ...]  # that would hold for the home
    nearby: tuple[LocalPlan, ...]  # other proposals
    near: int  # within how many metres of the home we looked for those


class Heritage(Frozen):
    is_listed: bool  # fredet
    preservation_value: int | None  # bevaringsværdi: 1 is the highest, and 9 the lowest


class Hollow(Frozen):
    """A place where rain can collect. The map does not know about drains."""

    depth: Decimal  # metres, at the deepest point
    rain: Decimal  # the millimetres of rain that fill it
    area: Decimal  # m²


class WaterThreat(StrEnum):
    FLOOD = "flood"
    EROSION = "erosion"


class Water(Frozen):
    hollow: Hollow | None  # the one at the home that fills first
    threats: tuple[WaterThreat, ...]  # what the municipality has marked the place for
    # Without any marked area in the whole municipality, a missing mark tells nothing about the home.
    municipality_has_marks: bool


class NatureType(StrEnum):
    """The nature that § 3 of the law on nature protection (naturbeskyttelsesloven) protects."""

    LAKE = "lake"  # sø, also a pond
    BOG = "bog"  # mose
    MEADOW = "meadow"  # eng
    SALT_MEADOW = "salt_meadow"  # strandeng
    HEATH = "heath"  # hede
    GRASSLAND = "grassland"  # overdrev
    UNKNOWN = "unknown"  # The register does not say which.


class NatureArea(Frozen):
    type: NatureType
    on_plot: Number  # m² of it that lie on the plot


class Nature(Frozen):
    """The protected nature on the plot of a home. The register is a guide, so nature can be missing in it."""

    areas: tuple[NatureArea, ...]  # the largest first
    share: Number  # percent of the plot that they cover together. Above 0 as soon as there is one.
    has_stream: bool  # on the plot or at its edge
    # Within 100 m of the plot, and also on it.
    types_nearby: tuple[NatureType, ...]
    has_stream_nearby: bool

    @property
    def is_nearby(self) -> bool:
        return bool(self.types_nearby) or self.has_stream_nearby


class OpenWaterType(StrEnum):
    LAKE = "lake"  # also a pond
    STREAM = "stream"  # not one in a pipe


class OpenWater(Frozen):
    """A lake, or all streams near a plot with the same protection."""

    type: OpenWaterType
    distance: Number  # whole metres from the plot. 0 for a lake on the plot, and for a stream at its edge.
    on_plot: Number  # m² of a lake that lie on the plot. 0 for streams.
    is_protected: bool  # registered as protected nature (§ 3)


class OpenWaters(Frozen):
    """The lakes and streams within 100 m of a plot. Small garden ponds are not on the map."""

    waters: tuple[OpenWater, ...]  # the nearest first

    def has(self, type_: OpenWaterType, *, on_plot: bool) -> bool:
        return any(one.type is type_ and (one.distance == 0 or not on_plot) for one in self.waters)


class Checked[T](Frozen):
    """What a register answered about the place of a home."""

    looked_up: datetime
    found: T | None  # None when the register has nothing about it


class Surroundings(Frozen):
    """What the registers say about a home and its place. None means "not checked", never "no risk"."""

    property: Checked[Property] | None = None
    buildings: Checked[Buildings] | None = None
    soil: Checked[Soil] | None = None
    noise: Checked[Noise] | None = None
    valuation: Checked[Valuation] | None = None
    price_index: Checked[PriceIndex] | None = None
    plans: Checked[Plans] | None = None
    heritage: Checked[Heritage] | None = None
    water: Checked[Water] | None = None
    school_district: Checked[SchoolDistricts] | None = None
    nature: Checked[Nature] | None = None
    open_water: Checked[OpenWaters] | None = None


class ParkingKind(StrEnum):
    GARAGE = "garage"
    CARPORT = "carport"


class CoveredParking(Frozen):
    """One garage or carport. A home can have several."""

    kind: ParkingKind
    area: Decimal | None = None


type Confidence = Literal["high", "medium", "low"]
type FactValue = bool | int | str
type Parking = Literal["closed", "open"]  # a garage or a carport
type ParkingPlacement = Literal["integrated", "attached", "freestanding"]

# The fact of the state of the electrical installations, which only a report can state.
ELECTRICAL_STATE = "electrical_state"
_NO_ELECTRICAL_REPORT = sentence(TextKey.REASON_NO_ELECTRICAL_REPORT)


class Quoted(Frozen):
    """What a model read in a text, with the passage that proves it."""

    value: FactValue
    quote: str  # exactly as the text has it
    confidence: Confidence
    tries: int = 1  # how often the model had to answer until the quote held


class Evidence(Frozen):
    """One thing that a fact rests on: a passage of a text, a photo, or a finding of a report.

    A fact can rest on several of them, in any mix.
    """

    text: str | None = None  # the id of the text, such as "text:danbolig"
    quote: str | None = None  # exactly as the text has it
    photo: int | None = None  # the number of the photo, from 1, among those that the model got
    finding: str | None = None  # the id of a finding, such as "finding:7"

    @model_validator(mode="after")
    def is_one_thing(self) -> Evidence:
        kinds = (self.text is not None, self.photo is not None, self.finding is not None)
        if sum(kinds) != 1 or (self.text is not None) != (self.quote is not None):
            raise ValueError("evidence must be one of: a text with a quote, a photo, or a finding")
        return self


class FoundFact(Frozen):
    """A fact that one reading of a home found, with all that it rests on."""

    value: FactValue
    confidence: Confidence
    evidence: tuple[Evidence, ...] = ()
    tries: int = 1  # how often the model had to answer until evidence held


class ConflictSide(Frozen):
    """One answer of a fact whose sources disagree, with its evidence."""

    value: FactValue
    evidence: tuple[Evidence, ...] = ()


class Conflict(Frozen):
    """A fact whose sources disagree, such as a state that a photo shows and a year that a text states."""

    key: str
    sides: tuple[ConflictSide, ...]  # the answers that disagree, each with its evidence


class ReadParking(Frozen):
    """A garage or carport, as the texts and the photos of a home describe it."""

    kind: FoundFact
    cars: FoundFact | None = None
    placement: FoundFact | None = None
    ev_charger: FoundFact | None = None


class TextFacts(Frozen):
    """What a model read in one text."""

    facts: dict[str, Quoted]  # by the keys of `FACTS` in `facts.py`
    parking: tuple[ReadParking, ...]
    unverified: tuple[str, ...]  # what the model claimed without a proof
    questions: tuple[str, ...]  # for the agent
    own_questions: tuple[str, ...] = ()  # the keys of the questions of the household that it answers


class ListingReading(Frozen):
    """What the last reading by a model proves about the text of now."""

    at: datetime
    found: TextFacts
    is_old: bool = False  # Whether the agent has changed the text since. Then some facts can be gone.


class Seen(Frozen):
    """What a model saw in a photo. It is less certain than what it read in a text."""

    value: FactValue
    photo: str  # the address of the photo that shows it
    confidence: Confidence
    quote: str | None = None  # the passage of the text that the fact also rests on


class PhotoFacts(Frozen):
    """What a model saw in the photos of one listing."""

    facts: dict[str, Seen]  # by the keys of `FACTS` in `facts.py`
    asked: tuple[str, ...]  # the keys of all facts that it looked for
    missed: tuple[str, ...] = ()  # the addresses of photos that we could not get then, but perhaps later


class PhotoReading(Frozen):
    """The last time that a model looked at the photos of a listing."""

    at: datetime
    model: str
    shown: int  # how many photos it got
    found: PhotoFacts


class CitedFinding(Frozen):
    """A finding of a report, as one reading of a home cites it."""

    id: str  # such as "finding:7"
    kind: DocumentKind  # never a local plan
    page: int  # from 1
    about: str
    quote: str
    grade: str | None = None
    at: date | None = None  # the date of the report: when its period starts, or the day it was added


class HomeFacts(Frozen):
    """What one reading of all the texts and the photos of a home found."""

    facts: dict[str, FoundFact]  # by the keys of `FACTS` in `facts.py`
    parking: tuple[ReadParking, ...]
    conflicts: tuple[Conflict, ...] = ()
    unverified: tuple[str, ...] = ()  # what the model claimed without evidence that holds
    questions: tuple[str, ...] = ()  # for the agent
    own_questions: tuple[str, ...] = ()  # the keys of those of the household that it answers
    not_real: tuple[int, ...] = ()  # the photos that show how the home could look, not how it is


class HomeReading(Frozen):
    """One reading of all the texts and the photos of a home, and what each fact rests on."""

    at: datetime
    model: str
    fingerprint: str  # of all its inputs, so that a change makes the reading old
    found: HomeFacts
    texts: dict[str, str] = {}  # the texts that it read, by their id, such as "text:danbolig"
    sources: dict[str, str] = {}  # the id of each text -> the source of its listing
    photos: tuple[str, ...] = ()  # the addresses of the photos that it got, by their number
    missed: tuple[str, ...] = ()  # the addresses of the photos that we could not get
    photo_source: str = ""  # the source of the listing whose photos it got
    findings: tuple[CitedFinding, ...] = ()  # those that it could cite, by their id
    is_old: bool = False  # whether the texts have changed since this reading


class ElectricalState(Frozen):
    """What the graded findings of the electrical report say about the installations."""

    state: FactValue | None  # None when we cannot know it
    why: Sentence | None = None  # why the state is unknown
    findings: tuple[CitedFinding, ...] = ()  # the findings that it rests on, with their pages
    at: datetime | None = None  # when the report was read


class Fact(Frozen):
    """A fact about a home that counts, from a model or from the user."""

    value: FactValue
    source: str | None  # the source whose text or photo states it. None when the user says it.
    at: datetime
    photo: str | None = None  # the address of the photo that shows it. None when a text or the user says it.


class ListingFields(Frozen):
    """What a source states about a home. None means "not stated", which is different from "no"."""

    price: Decimal | None = None
    # For a cooperative home (teknisk pris): the price and its part of the association's debt.
    technical_price: Decimal | None = None
    # Ejerudgift per month: property taxes, insurance and fixed fees. For a cooperative home it is the fee to
    # the association (boligydelse), which also pays for its debt.
    owner_cost: Decimal | None = None
    # The fee to the association per month (fællesudgifter), when the source states it on its own. The owner
    # cost includes it by law, so it is never added to that.
    association_fee: Decimal | None = None
    living_area: Decimal | None = None
    plot_size: Decimal | None = None  # For an apartment, sources give the plot of the whole building.
    # True when a source shows that the stated plot belongs to an association, and is not the home's own.
    is_plot_shared: bool | None = None
    is_for_all_year: bool | None = None  # For a plot: whether its house may be lived in all year.
    rooms: int | None = None
    bathrooms: int | None = None
    toilets: int | None = None
    floors: int | None = None  # For an apartment, sources often give the floors of the whole building.
    floor: int | None = None  # The floor that an apartment is on. 0 is the ground floor, and -1 the basement.
    has_lift: bool | None = None
    build_year: int | None = None
    # The last year of a rebuilding or an extension. It does not say what was done. None is not "never".
    rebuilt_year: int | None = None
    energy_label: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    posted: date | None = None
    covered_parking: tuple[CoveredParking, ...] | None = None  # None when the source mentions none

    def completed_by(self, other: ListingFields) -> ListingFields:
        """These fields, with the values of `other` where this one states nothing."""
        stated = {
            name: value for name in type(self).model_fields if (value := getattr(self, name)) is not None
        }
        return other.model_copy(update=stated)

    def parking_area(self, kind: ParkingKind | None = None) -> Decimal | None:
        """The total area of the garages, the carports or both. None when we know of none or miss an area."""
        areas = [one.area for one in self.covered_parking or () if kind in (None, one.kind)]
        known = [area for area in areas if area is not None]
        return sum(known, Decimal(0)) if areas and len(known) == len(areas) else None


class RegisterFacts(Frozen):
    """The facts of a home that a public register states, in the form of a listing."""

    register_name: str
    looked_up: datetime
    fields: ListingFields


def _facts_of(buildings: Buildings, *, is_own_building: bool) -> ListingFields:
    main = buildings.main
    fields = ListingFields(
        living_area=buildings.unit.living_area,
        rooms=buildings.unit.rooms,
        bathrooms=buildings.unit.bathrooms,
        toilets=buildings.unit.toilets,
        build_year=main.build_year,
        rebuilt_year=main.rebuilt_year,
    )
    if not is_own_building:
        return fields
    parking = [
        CoveredParking(kind=kind, area=area)
        for kind, area in [(ParkingKind.GARAGE, main.garage), (ParkingKind.CARPORT, main.carport)]
        if area
    ]
    parking += [
        CoveredParking(kind=ParkingKind(one.kind), area=one.footprint or one.area)
        for one in buildings.others
        if one.kind in (BuildingKind.GARAGE, BuildingKind.CARPORT)
    ]
    # Nothing in the register is "not stated", because an owner can have forgotten to report it. The floors
    # are left out, because agents count the attic and the basement too.
    return fields.model_copy(update={"covered_parking": tuple(parking) or None})


class ListingId(Frozen):
    """Names one listing."""

    source: str
    external_id: str  # the ID that the source itself uses


class ListingRef(Frozen):
    """A home in a source's result list, with the basic fields that the list shows."""

    source: str
    external_id: str
    url: str
    case_number: str | None = None  # the selling agent's number, in the form that all indexes write
    # The listing of the selling agent, which has the details. None when we cannot tell which one it is.
    seller_listing: ListingId | None = None
    # Where the page of that listing is, when an earlier round found it. Some sites have no other way to it.
    seller_url: str | None = None
    agent: str | None = None  # the selling agent, when the source tells
    address: Address
    home_type: HomeType
    status: Status = Status.FOR_SALE
    fields: ListingFields = ListingFields()

    @property
    def own(self) -> bool:
        """Whether the source sells the home itself."""
        return self.seller_listing == ListingId(source=self.source, external_id=self.external_id)


class UnreadableEntry(Frozen):
    """A home in a source's result list that we could not read."""

    external_id: str | None  # None when we cannot tell which home it is
    reason: str


class Problem(Frozen):
    """A part of a page that looks changed, so we could not read its facts."""

    part: str
    facts: tuple[str, ...]  # the names of the listing fields that the part gives, or "text"


class Photo(Frozen):
    """A picture on a listing page. We store its address, and get the file only to read it."""

    url: str
    caption: str | None = None  # what the page says that it shows
    is_floor_plan: bool = False


class ListingShop(Frozen):
    """The shop that handles a sale, as a listing page names it.

    A shop has a number on the chain's site, a link to its page, or both. A chain with a single office is its
    own shop: its pages name no shop, and the general address of the agent counts as the shop's.
    """

    number: str | None = None  # the shop's number on the chain's site
    link: str | None = None  # the page of the shop on the chain's site
    name: str | None = None  # what the listing page calls the shop


class Shop(Frozen):
    """A shop of a chain that handles the sale of one or more homes."""

    agent: str
    number: str | None = None  # the shop's number on the chain's site
    link: str | None = None  # the page of the shop on the chain's site
    name: str | None = None  # what its page or a listing page calls it
    email: str | None = None  # its own general address. None until we read one.
    read: datetime | None = None  # when we last tried to read its page. None when it names none.


class ShopFacts(Frozen):
    """What the page of a shop states about the shop."""

    name: str | None = None
    email: str | None = None  # the general address of the shop, never one of a person


class ListingDetails(Frozen):
    """What the selling agent's page about a home states."""

    fields: ListingFields
    text: str | None = None
    photos: tuple[Photo, ...] = ()
    url: str | None = None  # the link of the page, when it is not the link in the result list
    is_sold: bool | None = None  # None when the page does not say
    shop: ListingShop | None = None  # the shop that handles the sale. None when the page names none.
    problems: tuple[Problem, ...] = ()

    @property
    def unreadable(self) -> frozenset[str]:
        """The facts that the page may state, in parts that we could not read."""
        return frozenset(fact for problem in self.problems for fact in problem.facts)


class DocumentKind(StrEnum):
    """What a document that the user adds is."""

    CONDITION = "condition"  # tilstandsrapport
    ELECTRICAL = "electrical"  # elinstallationsrapport
    PLAN = "plan"  # lokalplan
    ASSOCIATION = "association"  # the papers of an owners' association, and the prospectus of the sale
    ENERGY = "energy"  # energimærkningsrapport


# The reports of the sale. A newer one of the same kind replaces the old one.
REPORTS = frozenset({DocumentKind.CONDITION, DocumentKind.ELECTRICAL})


class Finding(Frozen):
    """What a model found in a document, with the passage that proves it."""

    about: str  # a topic of the kind of document, or else the part of the home
    quote: str  # exactly as the page has it, unless the model read a picture of the page
    page: int  # from 1
    grade: str | None = None  # in the scale of the document. None when it states none that we can prove.
    is_seen: bool = False  # Whether the quote comes from a picture of the page, so nothing proves it.
    is_grade_seen: bool = False  # the same for the grade


class Unread(StrEnum):
    """Why a page of a document is not read."""

    NO_TEXT = "no_text"  # and the user did not allow pictures
    TOO_LONG = "too_long"
    BAD_REPLY = "bad_reply"


class DocumentReading(Frozen):
    """What a model read in a document."""

    at: datetime
    model: str
    has_pictures: bool  # whether the user allowed pictures of the pages
    findings: tuple[Finding, ...]
    unread: Mapping[int, Unread]  # by page
    unproven: tuple[int, ...]  # the pages with a finding that had no real quote, so we left it out
    # A hash of what we asked. It tells whether the reading holds for another home, or for this one still.
    context: str | None = None


class ReportPart(StrEnum):
    """What a report of an apartment is about. Its common property has reports of its own."""

    HOME = "home"
    COMMON = "common"  # fællesarealer


class HomeDocument(Frozen):
    """A document about a home, that the user added or the tool fetched."""

    id: int
    kind: DocumentKind
    name: str
    added: datetime
    pages: int
    url: str | None = None  # where the tool fetched it. None when the user added it
    reading: DocumentReading | None = None  # the last one
    period_start: date | None = None  # the period in which a report is valid, as page 1 states it
    period_end: date | None = None
    part: ReportPart | None = None  # for the report of an apartment

    @property
    def newest_first(self) -> tuple[date, datetime, int]:
        """The order of reports of one kind: the one whose period starts last.

        A report whose period we do not know counts from the day that it was added, because an older report
        must not replace it.
        """
        return (self.period_start or self.added.date(), self.added, self.id)


class Correction(Frozen):
    """What the user says about a fact. It wins over a model."""

    value: FactValue | None  # None when the user only rejects what the model read
    at: datetime


class Listing(Frozen):
    """What one source says about a home."""

    id: int
    home_id: int  # The stored home that it came with. Combined homes keep their listings.
    source: str
    url: str
    own: bool  # whether the source sells the home itself, and so has its details
    in_index: bool  # Whether a result list showed it. Otherwise we know it from its page only.
    agent: str | None
    status: Status
    fields: ListingFields
    text: str | None
    # Whether we have read the seller's page since the home's entry in a result list last changed.
    is_read: bool
    unreadable: frozenset[str] = frozenset()  # the facts in changed parts of that page
    first_seen: datetime
    updated: datetime  # when a stored value last changed
    case_number: str | None = None  # of the selling agent, as the index shows it
    shop: Shop | None = None  # the shop of the agent that handles the sale, when we know one
    misses: int = 0  # runs in a row in which the site of the seller had no page for this listing
    first_miss: datetime | None = None  # the first of those runs. None while `misses` is 0
    missed_by: str | None = None  # the source of the site that had no page


def _rank(listing: Listing) -> tuple[int, float]:
    """The place among the listings of one home. The lowest comes first.

    A seller's page that is older than the index's entry comes last. Otherwise a home would keep its old price
    for as long as we cannot read the page. The seller's own result list is an index too.
    """
    if listing.own and listing.is_read:
        group = 0
    elif listing.in_index and listing.status is Status.FOR_SALE:
        group = 1
    else:
        group = 2
    return group, -listing.updated.timestamp()


class MissingPage(Frozen):
    """Why a home is perhaps no longer for sale: the site of its seller has no page for it."""

    seller: str  # the source of the site that has no page
    since: datetime  # the first of the runs in a row without a page
    indexes: tuple[str, ...]  # the indexes that still list the home


class Home(Frozen):
    """One dwelling, with what its listings say. It has at least one listing."""

    id: int
    address: Address
    home_type: HomeType
    areas: frozenset[Area]  # the areas whose searches showed this home
    listings: tuple[Listing, ...]
    address_lookup: AddressLookup | None = None  # None until the address register has answered
    surroundings: Surroundings = Surroundings()
    corrections: Mapping[str, Correction] = {}  # what the user says about the facts, by their keys
    documents: tuple[HomeDocument, ...] = ()  # those that the user added come first
    reading: HomeReading | None = None  # the last one, of the texts and the photos together
    electrical: ElectricalState | None = None  # what the electrical report says about the installations
    possible_duplicates: tuple[int, ...] = ()  # other homes for sale that may be this one
    kept_apart: tuple[int, ...] = ()  # homes that the user says are not this one

    @cached_property
    def position(self) -> Position | None:
        """The point of the address register, or else the point that a listing states."""
        if self.address_lookup and (found := self.address_lookup.found):
            return Position(latitude=found.latitude, longitude=found.longitude, source=None)
        for listing in self.ranked:
            latitude, longitude = listing.fields.latitude, listing.fields.longitude
            if latitude is not None and longitude is not None:
                return Position(latitude=latitude, longitude=longitude, source=listing.source)
        return None

    @property
    def site(self) -> Site | None:
        """The place to ask the registers about. None until the address register has found the home.

        The point of a listing does not count, because it can be wrong.
        """
        found = self.address_lookup.found if self.address_lookup else None
        if found is None:
            return None
        return Site(
            street=self.address.street,
            postcode=self.address.postcode,
            municipality=found.municipality,
            point=(found.longitude, found.latitude),
            register_id=found.register_id,
            is_house_number=found.is_house_number,
        )

    @cached_property
    def ranked(self) -> tuple[Listing, ...]:
        """The listings in the order in which their values count: the seller's first, then the newest."""
        return tuple(sorted(self.listings, key=_rank))

    @cached_property
    def fields(self) -> ListingFields:
        """Each value from the first listing that states it, or else from a public register."""
        fields = ListingFields()
        for listing in self.ranked:
            fields = fields.completed_by(listing.fields)
        for facts in self.registered:
            fields = fields.completed_by(facts.fields)
        return fields

    @cached_property
    def registered(self) -> tuple[RegisterFacts, ...]:
        """What the public registers state about the facts that a listing can have."""
        facts = []
        land = self.surroundings.property
        if land and land.found and (plot_size := land.found.plot_size):
            fields = ListingFields(plot_size=plot_size)
            facts.append(RegisterFacts(register_name="Matriklen", looked_up=land.looked_up, fields=fields))
        buildings = self.surroundings.buildings
        if buildings and buildings.found and self.home_type.has_building:
            fields = _facts_of(buildings.found, is_own_building=not self.home_type.is_shared)
            facts.append(RegisterFacts(register_name="BBR", looked_up=buildings.looked_up, fields=fields))
        return tuple(facts)

    @cached_property
    def facts(self) -> dict[str, Fact]:
        """Each fact from the user, or else from the reading of the texts and the photos."""
        found: dict[str, Fact] = {}
        if self.reading is not None:
            for key, one in self.reading.found.facts.items():
                found[key] = self._fact_of(one)
            for garage in reversed(self.reading.found.parking):
                if garage.placement:
                    found["garage_placement"] = Fact(
                        value=str(garage.placement.value).capitalize(),
                        source=self._fact_of(garage.placement).source,
                        at=self.reading.at,
                    )
            if self.reading.found.parking:
                # A garage that a text names proves more than a claim that there is none.
                found.setdefault(
                    "has_covered_parking",
                    Fact(
                        value=True,
                        source=self._fact_of(self.reading.found.parking[0].kind).source,
                        at=self.reading.at,
                    ),
                )
        if self.electrical and self.electrical.state is not None:
            at = self.electrical.at or (self.reading.at if self.reading else None)
            if at is not None:
                found["electrical_state"] = Fact(value=self.electrical.state, source=None, at=at)
        for key, correction in self.corrections.items():
            found.pop(key, None)
            if correction.value is not None:
                found[key] = Fact(value=correction.value, source=None, at=correction.at)
        return found

    def _fact_of(self, one: FoundFact) -> Fact:
        """A fact of the reading, named by the source of the first thing that it rests on."""
        reading = self.reading
        if reading is None:
            raise ValueError("a fact of a home without a reading")
        text_id = next((piece.text for piece in one.evidence if piece.text is not None), None)
        number = next((piece.photo for piece in one.evidence if piece.photo is not None), None)
        finding_id = next((piece.finding for piece in one.evidence if piece.finding is not None), None)
        source = reading.sources.get(text_id, "") if text_id is not None else ""
        if not source and number is not None and 1 <= number <= len(reading.photos):
            source = reading.photo_source
        if not source and finding_id is not None:
            cited = next((one for one in reading.findings if one.id == finding_id), None)
            source = f"{cited.kind.value} report" if cited else ""
        url = (
            reading.photos[number - 1] if number is not None and 1 <= number <= len(reading.photos) else None
        )
        return Fact(value=one.value, source=source or None, at=reading.at, photo=url)

    def is_read_for(self, key: str, *, is_own: bool = False, in_text: bool = True) -> bool:
        """Whether the model has looked for this fact. The household can add a question later.

        `in_text` is False for a fact that only a photo shows.
        """
        if self.reading is None:
            return False
        return not is_own or key in self.reading.found.own_questions

    def why_no_fact(self, key: str, *, is_own: bool = False, in_text: bool = True) -> Sentence:
        """Why we do not know a fact, for the user.

        The household can add an own question after a reading. That reading then says nothing about it.
        """
        if key in self.corrections:
            return sentence(TextKey.REASON_REJECTED)
        if key == ELECTRICAL_STATE:
            return self.electrical.why if self.electrical and self.electrical.why else _NO_ELECTRICAL_REPORT
        reading = self.reading
        if reading is None or (is_own and key not in reading.found.own_questions):
            has_text = any(listing.text for listing in self.listings)
            return sentence(TextKey.REASON_TEXT_NOT_READ if has_text else TextKey.REASON_NO_TEXT)
        if key in reading.found.unverified:
            return sentence(TextKey.REASON_NO_REAL_QUOTE)
        if reading.is_old:
            return sentence(TextKey.REASON_TEXT_CHANGED)
        if not in_text:
            is_missed = bool(reading.missed)
            return sentence(TextKey.REASON_NONE_OF_THE_PHOTOS if is_missed else TextKey.REASON_NO_PHOTO_SHOWS)
        return sentence(TextKey.REASON_NOT_IN_TEXT)

    @cached_property
    def read_parking(self) -> tuple[ReadParking, ...]:
        """The garages and carports that the reading of the home names."""
        correction = self.corrections.get("has_covered_parking")
        if correction and correction.value is not True:
            return ()
        return self.reading.found.parking if self.reading else ()

    def stated_by(self, read: Callable[[ListingFields], object]) -> Listing | None:
        """The listing whose value counts. `read` takes the value from the fields of a listing."""
        return next((listing for listing in self.ranked if read(listing.fields) is not None), None)

    @cached_property
    def status(self) -> Status:
        """A home is for sale while an index shows it, unless a source says that it is sold."""
        current = [listing for listing in self.listings if listing.in_index or listing.is_read]
        if any(listing.status is Status.SOLD for listing in current):
            return Status.SOLD
        if any(listing.in_index and listing.status is Status.FOR_SALE for listing in current):
            return Status.FOR_SALE
        return Status.GONE

    @cached_property
    def perhaps_gone(self) -> MissingPage | None:
        """Why the home is perhaps no longer for sale, or None when no source says so.

        The site of its seller has had no page for it in two complete runs in a row, while an index still
        lists it. The home counts as "perhaps" gone, not gone: only an index that no longer shows it can
        end it. A seller that still lists the home itself, or whose page we have read, says that it is for
        sale, so there is no mark then. The mark says nothing about the home, so it changes no score.
        """
        if self.status is not Status.FOR_SALE or self.seller_listing is not None:
            return None
        shown = [one for one in self.listings if one.in_index and one.status is Status.FOR_SALE]
        # `first_miss` and `missed_by` always exist once `misses` is above 0, but the database can be old.
        missed = [
            (one.first_miss, one) for one in shown if one.misses >= 2 and one.first_miss and one.missed_by
        ]
        if not shown or len(missed) != len(shown):
            return None
        since, first = min(missed, key=lambda pair: pair[0])
        return MissingPage(
            seller=first.missed_by or "",
            since=since,
            indexes=tuple(sorted({one.source for one in shown})),
        )

    @property
    def shown_by(self) -> frozenset[str]:
        """The indexes that show the home for sale."""
        return frozenset(
            one.source for one in self.listings if one.in_index and one.status is Status.FOR_SALE
        )

    @cached_property
    def replaced(self) -> frozenset[int]:
        """The reports that a newer one of the same kind and part replaces. The newest one counts."""
        newest: dict[tuple[DocumentKind, ReportPart | None], HomeDocument] = {}
        for document in self.documents:
            key = (document.kind, document.part)
            if document.kind in REPORTS and (
                key not in newest or document.newest_first > newest[key].newest_first
            ):
                newest[key] = document
        return frozenset(
            one.id
            for one in self.documents
            if one.kind in REPORTS and newest[one.kind, one.part].id != one.id
        )

    @property
    def current_documents(self) -> tuple[HomeDocument, ...]:
        """The documents that count, without the reports that a newer one replaces."""
        return tuple(one for one in self.documents if one.id not in self.replaced)

    @property
    def seller_listing(self) -> Listing | None:
        """The listing of the selling agent. None when we have not found it."""
        return next((listing for listing in self.ranked if listing.own), None)

    @property
    def is_read(self) -> bool:
        """Whether we have read the seller's page since the home's entry in a result list last changed."""
        return any(listing.is_read for listing in self.listings)

    @property
    def unreadable(self) -> frozenset[str]:
        """The facts in changed parts of the pages that we read."""
        return frozenset(fact for listing in self.listings for fact in listing.unreadable)


class LoanType(StrEnum):
    """The Danish mortgage types that a search can choose.

    CITA is not one of them: its reference rate became DESTR on 1 January 2026. CIBOR loans are still issued.
    """

    FIXED = "fixed"
    F5 = "f5"
    F3 = "f3"
    F1 = "f1"
    DESTR = "destr"  # a short rate that changes every day
    CIBOR = "cibor"  # a short rate that changes every three months


# The longest interest-only period (afdragsfrihed) for a home all year and for a holiday home. Finans Danmark,
# "Lånegrænser, løbetider og afdragsfrihed", read on 31 December 2026:
# https://finansdanmark.dk/gode-raad/forstaa-dit-realkreditlaan/laanegraenser-loebetider-og-afdragsfrihed
MOST_INTEREST_ONLY_YEARS = 10


Percent = Annotated[Number, Field(ge=0, le=100)]
Amount = Annotated[Number, Field(ge=0)]


class LoanChoice(Frozen):
    """What a search changes in the loan. None means the value from the settings."""

    type: LoanType | None = None
    term_years: Annotated[int, Field(ge=1, le=40)] | None = None
    interest_rate: Annotated[Number, Field(ge=0, le=20)] | None = None  # percent per year
    interest_rate_entered: date | None = None
    # Years without repayment at the start of the mortgage (afdragsfrihed). 0 means none.
    interest_only_years: Annotated[int, Field(ge=0, le=MOST_INTEREST_ONLY_YEARS)] | None = None
    tax_rate: Percent | None = None  # the tax value of interest, in percent


class Budget(Frozen):
    """What the household can pay. A price limit is an ordinary limit, so it is not here."""

    cash: Amount | None = None  # What the household puts in. None counts as nothing.
    max_loan: Amount | None = None
    max_monthly_cost: Amount | None = None
    counts_heating: bool = True  # whether the monthly cost has heating in it
    if_unknown: IfUnknown = IfUnknown.FLAG
    loan: LoanChoice = LoanChoice()
