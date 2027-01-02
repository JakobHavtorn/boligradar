"""Sources of invented homes, for development and tests. No street, price or home here is real."""

from __future__ import annotations

import io
import random
import re
from collections.abc import Callable, Iterable, Iterator, Sequence
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import shapely
from PIL import Image, ImageDraw

from boligradar.app.collecting.look_up import WITH_BUILDING, WITH_OWN_PROPERTY, WITH_PRICE_INDEX
from boligradar.app.demo.demo_pdf import pdf
from boligradar.app.download import Download
from boligradar.app.storage.road_store import OpenNetwork
from boligradar.app.storage.settings import REGISTER_KEY_FILE
from boligradar.app.storage.site_store import SiteCheck
from boligradar.model import (
    VISITED,
    Address,
    Area,
    AreaKind,
    Border,
    Building,
    BuildingKind,
    Buildings,
    CoveredParking,
    Frozen,
    Heating,
    Heritage,
    Hollow,
    HomeType,
    ListingDetails,
    ListingFields,
    ListingId,
    ListingRef,
    ListingShop,
    LocalPlan,
    Nature,
    NatureArea,
    NatureType,
    Noise,
    NoiseLevel,
    OpenWater,
    OpenWaters,
    OpenWaterType,
    Parcel,
    ParkingKind,
    Photo,
    PlaceKind,
    PlanRules,
    Plans,
    Point,
    Polygon,
    PriceIndex,
    Property,
    RegisteredAddress,
    Roof,
    ShopFacts,
    Site,
    Soil,
    SoilCase,
    SoilStatus,
    Unit,
    Valuation,
    Water,
    WaterThreat,
)
from boligradar.registers.base import Answer, Found, NotFound
from boligradar.registers.datafordeler import KeyState
from boligradar.sources.base import TermsCheck
from boligradar.sources.local_plans import SITE as PLAN_SITE
from boligradar.travel.answers import Answers
from boligradar.travel.distance import distance_km
from boligradar.travel.network import NetworkError, NetworkInfo
from boligradar.travel.places import Entry, Places
from boligradar.travel.router import Leg, Mode
from boligradar.travel.timetables import TimetableInfo

_TOWNS = {"8000": "Aarhus C", "8700": "Horsens", "5700": "Svendborg", "5600": "Faaborg"}
_CENTRES = {"8000": (56.15, 10.20), "8700": (55.86, 9.85), "5700": (55.06, 10.61), "5600": (55.10, 10.24)}
_MUNICIPALITIES = {"8000": "751", "8700": "615", "5700": "479", "5600": "430"}
# How many of the homes are in each town, in percent, and what a m² costs there. A small town has few similar
# homes near each other, so some homes cannot be compared.
_SHARES = {"8000": 45, "8700": 30, "5700": 17, "5600": 8}
_PRICES_PER_M2 = {"8000": 42_000, "8700": 24_000, "5700": 20_000, "5600": 14_000}
_STREETS = ["Prøvevej", "Opdigtet Allé", "Eksempelstien", "Fantasivænget", "Modelbakken"]
_CHAIN = "Eksempelmægleren"  # the agent whose own pages we can read
_AGENTS = ["Opdigtet Bolig", _CHAIN]
# The shops of the invented chain, by the last part of the link to their pages. Every second home goes to
# the next one, and each page of a shop states the address of the shop.
_CHAIN_SITE = "https://example.com"
_SHOPS = {"vest": (_CHAIN, "Eksempelmægleren Vest"), "oest": (_CHAIN, "Eksempelmægleren Øst")}
# Homes that the chain took off its site, while the invented index still lists them. After two runs, they
# get the mark "Perhaps no longer for sale": the chain no longer shows them, so it cannot say that they
# are for sale, and no other site of their seller exists.
_TAKEN_OFF = {200_068}  # an apartment in 8000, of the chain "Eksempelmægleren"
_ONLY_CHAIN = 100_000  # the numbers of the homes that only the chain shows start here
_APARTMENTS = 200_000  # the numbers of the apartments start here
_OTHER_TYPES = 300_000  # the numbers of the holiday homes, the cooperative homes and the plots start here
_SQUARE = "Opdigtet Plads"  # where the apartments are
_FLOORS = ["st.", "1.", "2.", "3.", "4."]
_DOORS = ["tv.", "mf.", "th."]
DEMO_AREAS = [Area(kind=AreaKind.POSTCODE, code=code) for code in _TOWNS]


class InventedSource:
    """The same homes for the same seed. Like a real index, it has details for a part of its homes only."""

    name = "invented"
    terms = TermsCheck(date(2026, 12, 26), "Invented data has no terms.")
    reader_version = 1

    def __init__(self, count: int = 60, seed: int = 1, today: date | None = None) -> None:
        others = range(_OTHER_TYPES, _OTHER_TYPES + count // 2)
        numbers = [*range(1, count + 1), *_apartment_numbers(count), *others]
        self._homes = dict(_invent(number, seed, today or date.today()) for number in numbers)

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef]:
        for ref in self._homes:
            if ref.address.postcode == area.code and ref.home_type in home_types:
                yield ref

    def read(self, ref: ListingRef) -> ListingDetails:
        return self._homes[ref]


class InventedAgent:
    """An invented chain. It is an index too, and it misses some homes that the other one shows.

    Some of its pages state another price than the other index, or say that a home is sold.
    """

    name = _CHAIN
    terms = InventedSource.terms
    reader_version = 1

    def __init__(self, count: int = 60, seed: int = 1, today: date | None = None) -> None:
        only_here = range(_ONLY_CHAIN, _ONLY_CHAIN + count // 10)
        numbers = [*range(1, count + 1), *only_here, *_apartment_numbers(count)]
        self._homes = {str(one): _invent(one, seed, today or date.today()) for one in numbers}

    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef]:
        for number, (ref, _) in self._homes.items():
            if (
                self._is_listed(int(number))
                and ref.address.postcode == area.code
                and ref.home_type in home_types
            ):
                yield self._entry(ref)

    def _is_listed(self, number: int) -> bool:
        """Whether the chain's own result list shows this home, as `search` decides.

        The homes of the other types (from `_OTHER_TYPES` on) are not the chain's, so it never lists them.
        """
        return number < _OTHER_TYPES and number % 6 != 0 and number not in _TAKEN_OFF

    def _entry(self, ref: ListingRef) -> ListingRef:
        """The same home in this index, which gives its own numbers to the homes of other agents."""
        is_own = ref.agent == _CHAIN or _ONLY_CHAIN <= int(ref.external_id) < _APARTMENTS
        number = ref.external_id if is_own else f"x{ref.external_id}"
        return ref.model_copy(
            update={
                "source": self.name,
                "external_id": number,
                "url": f"https://example.com/chain/{number}",
                "agent": self.name if is_own else ref.agent,
                "seller_listing": ListingId(source=self.name, external_id=number) if is_own else None,
            }
        )

    def read(self, ref: ListingRef) -> ListingDetails | None:
        assert ref.seller_listing is not None
        ref, details = self._homes[ref.seller_listing.external_id]
        number = int(ref.external_id)
        # Every eleventh home that the chain's own result list still shows has no page, and so has each
        # home that the chain took off its site. A home that the result list does not show always has its
        # page: only the homes of `_TAKEN_OFF` are taken off the site, and they alone get the mark of a
        # home that is perhaps no longer for sale.
        if (number % 11 == 0 and self._is_listed(number)) or number in _TAKEN_OFF:
            return None
        price = ref.fields.price
        if price is not None and number % 3 == 0:
            price -= 50_000
        fields = details.fields.model_copy(update={"price": price, "living_area": ref.fields.living_area})
        url = f"https://example.com/chain/{number}"
        return details.model_copy(
            update={"fields": fields, "url": url, "is_sold": number % 13 == 0, "shop": _shop(number)}
        )

    def read_shop(self, link: str) -> ShopFacts:
        """The page of one of the invented shops states its name and its own address."""
        town = link.rpartition("/")[2]
        name = _SHOPS[town][1]
        return ShopFacts(name=name, email=f"{town}@eksempelmaegleren.example")


class InventedRegister:
    """An address register that sends no request. It does not know every address, like a real one."""

    name = "Invented register"
    credit = "Invented data"

    def lookup(self, questions: Sequence[Address]) -> list[Answer[RegisteredAddress]]:
        return [self._find(address) for address in questions]

    @staticmethod
    def _find(address: Address) -> Answer[RegisteredAddress]:
        chance = random.Random(f"{address.street}/{address.postcode}")
        is_on_road_only = not re.search(r"\d", address.street.partition(",")[0])
        if address.postcode not in _CENTRES or is_on_road_only or chance.random() < 0.08:
            return NotFound()
        register_id = str(UUID(int=chance.getrandbits(128)))
        building = address.street.partition(",")[0]
        if building.startswith(_SQUARE):  # All apartments of a building have the same point.
            chance = random.Random(f"{building}/{address.postcode}")
        latitude, longitude = _CENTRES[address.postcode]
        return Found(
            RegisteredAddress(
                register_id=register_id,
                municipality=_MUNICIPALITIES[address.postcode],
                latitude=latitude + chance.uniform(-0.04, 0.04),
                longitude=longitude + chance.uniform(-0.06, 0.06),
                is_house_number="," not in address.street,
            )
        )


class InventedPlaces[T: Frozen]:
    """Tells something invented about each place, and always the same."""

    name = "Invented register"
    credit = "Invented data"

    def __init__(self, invent: Callable[[random.Random], T | None]) -> None:
        self._invent = invent

    def lookup(self, questions: Sequence[Site]) -> list[Answer[T]]:
        answers = [self._invent(random.Random(f"{one.street}/{one.postcode}")) for one in questions]
        return [NotFound() if answer is None else Found(answer) for answer in answers]


def invented_site_checks() -> list[SiteCheck]:
    good_for = timedelta(days=7)
    return [
        SiteCheck("property", InventedPlaces(_property), good_for, WITH_OWN_PROPERTY),
        SiteCheck("buildings", InventedPlaces(_buildings), good_for, WITH_BUILDING),
        SiteCheck("plans", InventedPlaces(_plans), good_for),
        SiteCheck("heritage", InventedPlaces(_heritage), good_for),
        SiteCheck("water", InventedPlaces(_water), good_for),
        SiteCheck("soil", InventedPlaces(_soil), good_for),
        SiteCheck("nature", InventedPlaces(_nature), good_for),
        SiteCheck("open_water", InventedPlaces(_open_water), good_for),
        SiteCheck("noise", InventedPlaces(_noise), good_for),
        SiteCheck("valuation", InventedPlaces(_valuation), good_for, WITH_OWN_PROPERTY),
        SiteCheck("price_index", InventedPlaces(_price_index), good_for, WITH_PRICE_INDEX),
    ]


def _property(chance: random.Random) -> Property:
    number = chance.randrange(1_000_000, 9_999_999)
    parcel = Parcel(
        number=f"{chance.randrange(1, 90)}{chance.choice('abcd')}",
        district="Opdigtet By, Prøve",
        area=Decimal(chance.randrange(250, 1400)),
    )
    has_own_land = chance.random() < 0.9
    return Property(number=number, land_number=number, has_own_land=has_own_land, parcels=(parcel,))


def _buildings(chance: random.Random) -> Buildings | None:
    if chance.random() < 0.05:
        return None
    area, built = Decimal(chance.randrange(70, 230)), chance.randrange(1890, 2024)

    def building(kind: BuildingKind, size: Decimal, roof: Roof, heating: Heating | None = None) -> Building:
        return Building(
            kind=kind,
            build_year=built,
            rebuilt_year=None,
            area=size,
            living_area=size if kind is BuildingKind.HOME else None,
            footprint=size,
            garage=None,
            carport=None,
            floors=1,
            walls="Brick",
            roof=roof,
            can_have_asbestos_roof=roof is Roof.FIBRE_CEMENT,
            heating=heating,
            extra_heating=None,
        )

    heating = chance.choice([Heating.DISTRICT, Heating.DISTRICT, Heating.HEAT_PUMP, Heating.GAS])
    roof = chance.choice([Roof.CLAY, Roof.CLAY, Roof.FELT, Roof.CONCRETE, Roof.FIBRE_CEMENT])
    kinds = (BuildingKind.GARAGE, BuildingKind.OUTBUILDING)
    return Buildings(
        unit=Unit(living_area=area, rooms=max(2, int(area) // 28), bathrooms=1, toilets=2),
        main=building(BuildingKind.HOME, area, roof, heating),
        basement=Decimal(chance.choice([0, 0, 45, 80])),
        basement_to_live_in=Decimal(0),
        used_attic=Decimal(chance.choice([0, 0, 40])),
        others=tuple(building(one, Decimal(20), Roof.FELT) for one in kinds if chance.random() < 0.5),
    )


def _plans(chance: random.Random) -> Plans:
    rules = PlanRules(
        share=chance.choice([None, Decimal(25), Decimal(30), Decimal(40)]),
        floors=chance.choice([None, Decimal(2)]),
        height=Decimal("8.5"),
        zone="Byzone",
        part=chance.choice([None, "II"]),
    )

    def plan(name: str, *, is_proposal: bool) -> LocalPlan:
        return LocalPlan(
            number=str(chance.randrange(100, 999)),
            name=name,
            use="Boligområde",
            since=date(2026, 11, 2) if is_proposal else date(1970 + chance.randrange(50), 5, 1),
            until=date(2027, 1, 11) if is_proposal else None,
            url=f"{PLAN_SITE}/{chance.randrange(10_000)}.pdf",
            rules=None if is_proposal else rules,
        )

    has_plan, has_proposal = chance.random() < 0.7, chance.random() < 0.2
    return Plans(
        adopted=(plan("Opdigtet boligområde", is_proposal=False),) if has_plan else (),
        proposed=(),
        nearby=(plan("Opdigtede rækkehuse", is_proposal=True),) if has_proposal else (),
        near=500,
    )


def _heritage(chance: random.Random) -> Heritage | None:
    if chance.random() < 0.3:
        return None
    value = chance.randrange(3, 9) if chance.random() < 0.4 else None
    return Heritage(is_listed=chance.random() < 0.02, preservation_value=value)


def _soil(chance: random.Random) -> Soil:
    on_plot = chance.random() < 0.05
    case = SoilCase(
        number=f"999-{chance.randrange(10_000):05}",
        name=chance.choice(["Opdigtet renseri", "Opdigtet benzinsalg"]),
        statuses=(chance.choice([SoilStatus.SUSPECTED, SoilStatus.DOCUMENTED]),),
        nuance=None,
        distance=Decimal(0 if on_plot else chance.randrange(5, 100)),
        on_plot=on_plot,
    )
    return Soil(
        cases=(case,) if on_plot or chance.random() < 0.2 else (),
        near=100,
        in_classified_area=chance.random() < 0.5,
        report_url=None,
    )


def _nature(chance: random.Random) -> Nature:
    kinds = [one for one in (NatureType.LAKE, NatureType.MEADOW) if chance.random() < 0.15]
    areas = tuple(NatureArea(type=one, on_plot=Decimal(chance.randrange(100, 200))) for one in kinds)
    has_stream = chance.random() < 0.1
    return Nature(
        areas=areas,
        share=Decimal(20 * len(areas)),
        has_stream=has_stream,
        types_nearby=(*kinds, NatureType.BOG) if chance.random() < 0.1 else tuple(kinds),
        has_stream_nearby=has_stream or chance.random() < 0.1,
    )


def _open_water(chance: random.Random) -> OpenWaters:
    waters = [
        OpenWater(
            type=type_,
            distance=Decimal(distance),
            on_plot=Decimal(
                chance.randrange(100, 200) if type_ is OpenWaterType.LAKE and not distance else 0
            ),
            is_protected=chance.random() < 0.5,
        )
        for type_ in OpenWaterType
        if chance.random() < 0.3
        for distance in [chance.choice((0, 40, 80))]
    ]
    return OpenWaters(waters=tuple(sorted(waters, key=lambda one: one.distance)))


def _noise(chance: random.Random) -> Noise:
    road = chance.choice([None, None, None, 55, 60, 65])
    quiet = NoiseLevel(day=None, night=None, nearby=None)
    return Noise(
        road=NoiseLevel(day=road, night=road - 5 if road else None, nearby=road),
        all_roads_mapped=chance.random() < 0.8,
        rail=NoiseLevel(day=55, night=50, nearby=65) if chance.random() < 0.1 else quiet,
        airport=quiet,
    )


def _valuation(chance: random.Random) -> Valuation:
    value = Decimal(chance.randrange(20, 60)) * 100_000
    return Valuation(
        year=2024,
        property_value=value,
        land_value=(value * Decimal("0.6")).quantize(Decimal(1)),
        is_from_old_system=False,
        is_indexed=True,
        has_own_land=True,
        land_tax_rate=Decimal("7.4"),
        tax_year=2026,
    )


def _price_index(_: random.Random) -> PriceIndex:
    """Prices that rise by one each quarter."""
    quarters = [f"{year}K{quarter}" for year in range(1992, 2027) for quarter in range(1, 5)][:-2]
    index = {quarter: Decimal(20 + number) for number, quarter in enumerate(quarters)}
    return PriceIndex(houses=index, apartments=index, holiday_homes=index)


def _water(chance: random.Random) -> Water:
    hollow = Hollow(
        depth=Decimal(chance.randrange(10, 90)) / 100,
        rain=Decimal(chance.randrange(20, 300)),
        area=Decimal(chance.randrange(50, 900)),
    )
    return Water(
        hollow=hollow if chance.random() < 0.2 else None,
        threats=(WaterThreat.FLOOD,) if chance.random() < 0.08 else (),
        municipality_has_marks=True,
    )


class InventedBorders:
    """Draws a box around the homes of each invented town, and knows no other area."""

    name = "Invented register"
    credit = "Invented data"

    def lookup(self, questions: Sequence[Area]) -> list[Answer[Border]]:
        return [self._find(area) for area in questions]

    @staticmethod
    def _find(area: Area) -> Answer[Border]:
        if area.kind is not AreaKind.POSTCODE or area.code not in _CENTRES:
            return NotFound()
        west, south, east, north = _box(area.code)
        return Found(((((west, south), (east, south), (east, north), (west, north), (west, south)),),))


def _box(postcode: str) -> tuple[float, float, float, float]:
    """The west, south, east and north of an invented town."""
    latitude, longitude = _CENTRES[postcode]
    return longitude - 0.08, latitude - 0.05, longitude + 0.08, latitude + 0.05


class InventedPlans:
    """Writes the document of any plan, and asks nobody."""

    def __init__(self, sleep: Callable[[float], None]) -> None:
        self._sleep = sleep

    def fetch(self, url: str) -> bytes:
        self._sleep(1)
        return pdf("Lokalplan\n§ 7.2 Tage skal belægges med røde tegl.")


class InventedKey:
    """Asks nobody. Each key works, except one with "wrong" in it."""

    def __init__(self, folder: Path | None = None, file: str = REGISTER_KEY_FILE) -> None:
        """With a folder, it has a key in a file there."""
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
            (folder / file).write_text("invented-key-1234", encoding="utf-8")

    def key_state(self, *, try_now: bool = False) -> KeyState:
        return KeyState.WORKS

    def try_key(self, key: str) -> KeyState:
        return KeyState.REFUSED if "wrong" in key else KeyState.WORKS


class InventedPostcodes:
    """The invented towns that the box around a shape touches."""

    name = "Invented register"
    credit = "Invented data"
    problem: str | None = None

    def lookup(self, questions: Sequence[Polygon]) -> list[Answer[tuple[str, ...]]]:
        return [self._find(shape) for shape in questions]

    @staticmethod
    def _find(shape: Polygon) -> Answer[tuple[str, ...]]:
        longitudes, latitudes = zip(*shape[0], strict=True)
        found = []
        for code in _CENTRES:
            west, south, east, north = _box(code)
            is_beside = min(longitudes) > east or max(longitudes) < west
            if not is_beside and min(latitudes) <= north and max(latitudes) >= south:
                found.append(code)
        return Found(tuple(sorted(found))) if found else NotFound()


def _apartment_numbers(count: int) -> range:
    return range(_APARTMENTS, _APARTMENTS + count // 4)


def _invent_apartment(number: int, seed: int, today: date) -> tuple[ListingRef, ListingDetails]:
    """The apartments fill one building in each town, and then the next. A few listings leave out the floor.

    As on real pages, the plot and the number of floors are those of the building.
    """
    chance = random.Random(f"{seed}/{number}")
    place, town = divmod(number - _APARTMENTS, len(_TOWNS))
    building, inside = divmod(place, len(_FLOORS) * len(_DOORS))
    floor, door = divmod(inside, len(_DOORS))
    postcode = list(_TOWNS)[town]
    has_floor = inside != 7
    street = f"{_SQUARE} {building + 1}"
    if has_floor:
        street += f", {_FLOORS[floor]} {_DOORS[door]}"
    area = chance.randrange(40, 130)
    agent = chance.choice([InventedSource.name, _CHAIN])
    ref = ListingRef(
        source=InventedSource.name,
        external_id=str(number),
        url=f"https://example.com/homes/{number}",
        seller_listing=ListingId(source=agent, external_id=str(number)),
        agent=agent,
        address=Address(street=street, postcode=postcode, city=_TOWNS[postcode]),
        home_type=HomeType.APARTMENT,
        fields=ListingFields(
            price=_price(chance, postcode, area),
            living_area=Decimal(area),
            rooms=max(1, area // 28),
            floor=floor if has_floor else None,
            energy_label=chance.choice("ABCD"),
        ),
    )
    loan = "Ejerforeningen har et fælleslån, som er opdigtet. " if inside % 4 == 0 else ""
    details = ListingDetails(
        text=f"{street} is an invented apartment of {area} m². {loan}It has a balcony. "
        + _invented_facts(number, is_apartment=True),
        fields=ListingFields(
            owner_cost=Decimal(chance.randrange(1_500, 5_500)),
            plot_size=Decimal(1_200),
            floors=len(_FLOORS),
            has_lift=True if building == 0 else None,
            bathrooms=1,
            build_year=1950 + building,
            posted=today - timedelta(days=chance.randrange(1, 400)),
        ),
    )
    return ref, details


def _invent_other_type(number: int, seed: int, today: date) -> tuple[ListingRef, ListingDetails]:
    """The three types take turns, and so do the towns. Every second plot has no house number."""
    chance = random.Random(f"{seed}/{number}")
    place, kind = divmod(number - _OTHER_TYPES, 3)
    postcode = list(_TOWNS)[place % len(_TOWNS)]
    street = f"{_STREETS[place % len(_STREETS)]} {500 + 3 * place + kind}"
    area = Decimal(chance.randrange(50, 120))
    price = _price(chance, postcode, int(area))
    match home_type := (HomeType.HOLIDAY_HOME, HomeType.COOPERATIVE_HOME, HomeType.PLOT)[kind]:
        case HomeType.HOLIDAY_HOME:
            what = f"a holiday home of {area} m²"
            fields = ListingFields(living_area=area, plot_size=Decimal(chance.randrange(600, 2_000)), rooms=3)
        case HomeType.COOPERATIVE_HOME:
            what = f"a cooperative home of {area} m²"
            debt = area * chance.randrange(4_000, 12_000)
            technical = None if place % 6 == 5 else price // 2 + debt
            price, street = price // 2, f"{street}, {_FLOORS[place % 5]} {_DOORS[place % 3]}"
            fields = ListingFields(
                living_area=area, rooms=3, floor=place % 5, technical_price=technical, energy_label="C"
            )
        case _:
            size = Decimal(chance.randrange(600, 1_600))
            what, price = f"a plot of {size} m²", size * chance.randrange(300, 1_500)
            fields = ListingFields(plot_size=size, is_for_all_year=place % 3 != 2)
            if place % 2:
                street = f"{street.rpartition(' ')[0]}, Grund {place}"
    ref = ListingRef(
        source=InventedSource.name,
        external_id=str(number),
        url=f"https://example.com/homes/{number}",
        seller_listing=ListingId(source=InventedSource.name, external_id=str(number)),
        agent=InventedSource.name,
        address=Address(street=street, postcode=postcode, city=_TOWNS[postcode]),
        home_type=home_type,
        fields=fields.model_copy(update={"price": price}),
    )
    latitude, longitude = _CENTRES[postcode]
    fee = (2_500, 5_500) if home_type is HomeType.COOPERATIVE_HOME else (500, 2_500)
    details = ListingDetails(
        text=f"{street} is {what}, and invented.",
        fields=ListingFields(
            owner_cost=Decimal(chance.randrange(*fee)),
            build_year=1950 + place if home_type.has_building else None,
            latitude=latitude + chance.uniform(-0.04, 0.04),
            longitude=longitude + chance.uniform(-0.06, 0.06),
            posted=today - timedelta(days=chance.randrange(1, 400)),
        ),
    )
    return ref, details


def _invented_facts(number: int, *, is_apartment: bool = False) -> str:
    """Danish sentences for the invented model to read. Each home states other things."""
    sentences = [
        f"Taget er fra {2000 + number % 24}.",
        f"Køkkenet er fra {2005 + number % 19}.",
        f"Der er {2 + number % 3} soveværelser.",
        "Der er et bryggers og et kontor.",
        f"{'Altanen' if is_apartment else 'Haven'} vender mod {('syd', 'vest', 'nord', 'øst')[number % 4]}.",
        "Der er elevator." if is_apartment else "Haven er helt ugenert.",
        "Boligen er i god stand." if number % 2 else "Boligen skal renoveres.",
    ]
    stated = [one for place, one in enumerate(sentences) if (number + place) % 3]
    if number % 5 == 0 and not is_apartment:
        stated.append("I haven er der en lille havedam.")
    return " ".join(stated)


def _shop(number: int) -> ListingShop:
    """The invented shop that handles the sale of a home of the chain."""
    town = "vest" if number % 2 == 0 else "oest"
    return ListingShop(
        number="10" if town == "vest" else "20",
        link=f"{_CHAIN_SITE}/forretninger/{town}",
        name=_SHOPS[town][1],
    )


def _invent(number: int, seed: int, today: date) -> tuple[ListingRef, ListingDetails]:
    if number >= _OTHER_TYPES:
        return _invent_other_type(number, seed, today)
    if number >= _APARTMENTS:
        return _invent_apartment(number, seed, today)
    chance = random.Random(f"{seed}/{number}")
    [postcode] = chance.choices(list(_SHARES), weights=list(_SHARES.values()))
    home_type = chance.choice([HomeType.HOUSE, HomeType.HOUSE, HomeType.TERRACED_HOUSE])
    area = chance.randrange(70, 230)
    own = chance.random() < 0.6
    street = f"{chance.choice(_STREETS)} {number}"
    agent = InventedSource.name if own else chance.choice(_AGENTS)
    ref = ListingRef(
        source=InventedSource.name,
        external_id=str(number),
        url=f"https://example.com/homes/{number}",
        seller_listing=ListingId(source=agent, external_id=str(number)) if own or agent == _CHAIN else None,
        agent=agent,
        address=Address(street=street, postcode=postcode, city=_TOWNS[postcode]),
        home_type=home_type,
        fields=ListingFields(
            price=_price(chance, postcode, area),
            living_area=Decimal(area),
            plot_size=Decimal(chance.randrange(250, 1400)) if home_type is HomeType.HOUSE else None,
            rooms=None if chance.random() < 0.125 else max(2, area // 28),
            energy_label=chance.choice("ABCDEFG"),
        ),
    )
    latitude, longitude = _CENTRES[postcode]
    details = ListingDetails(
        photos=_photos(number),
        text=f"{street} is an invented home of {area} m². "
        f"It has a garden and a shed. {_invented_facts(number)}",
        fields=ListingFields(
            owner_cost=None if chance.random() < 0.1 else Decimal(chance.randrange(1_500, 5_500)),
            bathrooms=chance.choice([1, 1, 2]),
            toilets=chance.choice([1, 2, 2]),
            floors=chance.choice([1, 1, 2]),
            build_year=(built := chance.randrange(1890, 2024)),
            rebuilt_year=chance.randrange(built, 2025) if number % 4 == 0 else None,
            covered_parking=_parking(chance),
            latitude=latitude + chance.uniform(-0.04, 0.04),
            longitude=longitude + chance.uniform(-0.06, 0.06),
            posted=today - timedelta(days=chance.randrange(1, 400)),
        ),
    )
    return ref, details


_ROOMS = ("Facade", "Køkken", "Stue", "Badeværelse", "Have", "Garage")


def _photos(number: int) -> tuple[Photo, ...]:
    """Every third home has none."""
    if number % 3 == 0:
        return ()
    url = f"https://photos.example/{number}"
    rooms = (Photo(url=f"{url}/{at}", caption=room) for at, room in enumerate(_ROOMS))
    return (*rooms, Photo(url=f"{url}/plan", caption="Stueplan", is_floor_plan=True))


class InventedPhotos:
    """Draws a simple picture for each photo. It sends no request."""

    def __init__(self, site: str) -> None:
        self._site = site

    def download(self, path: str) -> bytes:
        number, _, name = path.removeprefix(f"{self._site}/").partition("/")
        chance = random.Random(number)
        picture = Image.new("RGB", (600, 400), "white" if name == "plan" else "#cfe3ee")
        draw = ImageDraw.Draw(picture)
        if name == "plan":
            for box in ((60, 60, 300, 340), (300, 60, 540, 200), (300, 200, 540, 340)):
                draw.rectangle(box, outline="black", width=6)
        else:
            draw.rectangle((0, 280, 600, 400), fill=chance.choice(["#9c7b58", "#7d9c5b", "#8d8d8d"]))
            wall = chance.choice(["#d9a441", "#b5533c", "#f3efe4"])
            draw.rectangle((150, 130, 450, 300), fill=wall, outline="black", width=3)
            draw.polygon([(130, 130), (300, 40), (470, 130)], fill="#5b3a29")
        file = io.BytesIO()
        picture.save(file, "PNG")
        return file.getvalue()


def _price(chance: random.Random, postcode: str, area: int) -> Decimal:
    """Up to a third above or below the usual price in the town."""
    per_m2 = _PRICES_PER_M2[postcode] * chance.randrange(67, 134) // 100
    return Decimal(per_m2 * area // 5_000 * 5_000)


def _parking(chance: random.Random) -> tuple[CoveredParking, ...] | None:
    """Most homes have none, and a few have two garages."""
    garages, carports = chance.choice([0, 0, 0, 0, 0, 0, 1, 1, 2]), chance.choice([0, 0, 1])
    found = [
        CoveredParking(kind=ParkingKind.GARAGE, area=Decimal(chance.randrange(15, 45)))
        for _ in range(garages)
    ] + [
        CoveredParking(kind=ParkingKind.CARPORT, area=Decimal(chance.randrange(12, 36)))
        for _ in range(carports)
    ]
    return tuple(found) or None


class InventedRoads:
    """Roads that are a third longer than a straight line, with invented places. It sends no request."""

    def __init__(self) -> None:
        self.download = Download("roads", lambda _: None, NetworkError)
        self.timetables = Download("timetables", lambda _: None, NetworkError)
        self._network = OpenNetwork(
            NetworkInfo(date(2026, 1, 2), 0, all_daycares=True, timetables=INVENTED_TIMETABLES),
            InventedRouter(),
            _invented_places(),
            Answers(None),
        )

    def network(self) -> OpenNetwork:
        return self._network


_INVENTED_PLACES = {  # how many near each town
    PlaceKind.SHOP: ("Prøvekøb", 5),
    PlaceKind.SCHOOL: ("Prøveskolen", 3),
    PlaceKind.DAYCARE: ("Børnehuset Prøven", 6),
    PlaceKind.STATION: ("Prøvested Station", 1),
    PlaceKind.PARK: ("Prøveparken", 2),
    PlaceKind.FOREST: ("Prøveskoven", 1),
    PlaceKind.LAKE: ("Prøvesøen", 1),
}


def _invented_places() -> Places:
    entries = []
    for postcode, (latitude, longitude) in _CENTRES.items():
        chance = random.Random(postcode)
        for kind, (name, count) in _INVENTED_PLACES.items():
            for number in range(1, count + 1):
                middle = shapely.Point(
                    longitude + chance.uniform(-0.05, 0.05), latitude + chance.uniform(-0.03, 0.03)
                )
                outline = middle if kind in VISITED else middle.buffer(0.004)
                entries.append(Entry(kind, name if count == 1 else f"{name} {number}", outline))
        shore = shapely.LineString([(longitude + 0.07, latitude - 0.1), (longitude + 0.07, latitude + 0.1)])
        entries.append(Entry(PlaceKind.COAST, "", shore))
    return Places(entries)


INVENTED_WEEKDAY = date(2027, 1, 28)
INVENTED_TIMETABLES = TimetableInfo(
    date(2026, 12, 23), date(2027, 3, 24), INVENTED_WEEKDAY, "", downloaded=date(2026, 12, 23)
)


def _invented_ride(km: float, arrive_by: time) -> Leg:
    minutes = 17 + km / 30 * 60
    leaves = datetime.combine(INVENTED_WEEKDAY, arrive_by) - timedelta(minutes=minutes)
    return Leg(minutes=minutes, km=km, leaves=leaves.time())


class InventedRouter:
    def legs(
        self,
        pairs: Iterable[tuple[Point, Point]],
        mode: Mode,
        bike_speed: float,
        arrive_by: time | None = None,
    ) -> list[Leg | None]:
        lengths = [distance_km(start, end) * 4 / 3 for start, end in pairs]
        if mode is Mode.TRANSIT:
            # A walk of 12 minutes to and from the stops, a wait of 5, and a line at 30 km/h.
            return [_invented_ride(km, arrive_by or time(8)) for km in lengths]
        speed = {Mode.BIKE: bike_speed, Mode.CAR: 40.0, Mode.WALK: 5.0}[mode]
        return [Leg(minutes=km / speed * 60, km=km) for km in lengths]

    def line(
        self, start: Point, end: Point, mode: Mode, bike_speed: float, leaves: time | None = None
    ) -> list[Point]:
        """Around one corner, as in a town with straight streets."""
        return [start, (end[0], start[1]), end]
