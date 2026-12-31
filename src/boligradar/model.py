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


class Quoted(Frozen):
    """What a model read in a text, with the passage that proves it."""

    value: FactValue
    quote: str  # exactly as the text has it
    confidence: Confidence
    tries: int = 1  # how often the model had to answer until the quote held


class ReadParking(Frozen):
    """A garage or carport, as a text describes it."""

    kind: Quoted
    cars: Quoted | None = None
    placement: Quoted | None = None
    ev_charger: Quoted | None = None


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


class ListingDetails(Frozen):
    """What the selling agent's page about a home states."""

    fields: ListingFields
    text: str | None = None
    photos: tuple[Photo, ...] = ()
    url: str | None = None  # the link of the page, when it is not the link in the result list
    is_sold: bool | None = None  # None when the page does not say
    email: str | None = None  # the address of the agent, when the page states one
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
    reading: ListingReading | None = None  # what a model read in the text. None until one has.
    photo_reading: PhotoReading | None = None  # what a model saw in the photos. None until one has looked.
    first_seen: datetime
    updated: datetime  # when a stored value last changed
    case_number: str | None = None  # of the selling agent, as the index shows it
    email: str | None = None  # of the selling agent, as its page states it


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
        """Each fact from the user, or else from the first text that states it, or else from a photo."""
        found = {
            key: Fact(value=seen.value, source=listing.source, at=look.at, photo=seen.photo)
            for listing, look in self._look
            for key, seen in look.found.facts.items()
        }
        for listing in reversed(self.ranked):
            if listing.reading:
                read = {key: quoted.value for key, quoted in listing.reading.found.facts.items()}
                for one in reversed(listing.reading.found.parking):
                    if one.placement:
                        read["garage_placement"] = str(one.placement.value).capitalize()
                for key, value in read.items():
                    found[key] = Fact(value=value, source=listing.source, at=listing.reading.at)
        for key, correction in self.corrections.items():
            found.pop(key, None)
            if correction.value is not None:
                found[key] = Fact(value=correction.value, source=None, at=correction.at)
        return found

    @property
    def photo_look(self) -> PhotoReading | None:
        """The look at the photos that counts. That of an earlier agent can show the home as it was."""
        return next((look for _, look in self._look), None)

    @property
    def _look(self) -> list[tuple[Listing, PhotoReading]]:
        return [(one, one.photo_reading) for one in self.ranked if one.photo_reading][:1]

    def is_looked_for(self, key: str) -> bool:
        """Whether a model has looked for this fact in the photos."""
        return self.photo_look is not None and key in self.photo_look.found.asked

    def is_read_for(self, key: str, *, is_own: bool = False, in_text: bool = True) -> bool:
        """Whether a model has looked for this fact. The household can add a question later.

        `in_text` is False for a fact that only a photo shows.
        """
        readings = [listing.reading.found for listing in self.listings if listing.reading and in_text]
        return self.is_looked_for(key) or any(not is_own or key in found.own_questions for found in readings)

    def why_no_fact(self, key: str, *, is_own: bool = False, in_text: bool = True) -> str:
        """Why we do not know a fact, in words for the user.

        The household can add an own question after a reading. That reading then says nothing about it.
        """
        if key in self.corrections:
            return "you rejected what the model read"
        look = self.photo_look
        not_seen = "none of the photos that we could get shows it" if look and look.found.missed else ""
        not_seen = not_seen or "no photo shows it"
        if not in_text:
            return not_seen if self.is_looked_for(key) else "no model has looked at the photos"
        reason = self._why_not_in_text(key, is_own=is_own)
        return f"{reason}, and {not_seen}" if self.is_looked_for(key) else reason

    def _why_not_in_text(self, key: str, *, is_own: bool) -> str:
        readings = [listing.reading for listing in self.listings if listing.reading]
        if is_own:
            readings = [one for one in readings if key in one.found.own_questions]
        if any(key in one.found.unverified for one in readings):
            return "the model gave no real quote"
        if any(one.is_old for one in readings):
            return "the text has changed since the model read it"
        if readings:
            return "not in the text"
        has_text = any(listing.text for listing in self.listings)
        return "the text is not read yet" if has_text else "no text to read"

    @cached_property
    def read_parking(self) -> tuple[ReadParking, ...]:
        """The garages and carports of the first text that names any."""
        correction = self.corrections.get("has_covered_parking")
        if correction and correction.value is not True:
            return ()
        readings = [listing.reading.found for listing in self.ranked if listing.reading]
        return next((found.parking for found in readings if found.parking), ())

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
