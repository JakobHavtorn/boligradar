"""What the page about one home shows: everything we know, and where it comes from."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from boligradar.app.home_page.document_view import DocumentView
from boligradar.app.home_page.reading_view import FactView, ReadingView, parking_facts
from boligradar.app.home_page.surroundings_view import SurroundingsView
from boligradar.app.home_page.travel_view import TravelView
from boligradar.app.home_page.views import (
    ChangeView,
    FailureView,
    HomeView,
    KnownValue,
    RateView,
    ScoreView,
    plain,
)
from boligradar.app.judging.assess import Costs
from boligradar.app.storage.assessment_store import Assessment
from boligradar.app.storage.history import Change, PricePoint, Snapshot, price_history, stated_since, timeline
from boligradar.app.storage.note_store import Notes
from boligradar.costs.earlier_sales import SinceLastSale, since_last_sale
from boligradar.costs.financing import LoanTerms
from boligradar.costs.maintenance import Line
from boligradar.facts import RENEWED_IN, does_not_fit
from boligradar.model import (
    Home,
    HomeType,
    Listing,
    LoanType,
    MissingPage,
    ParkingKind,
    Photo,
    PlaceKind,
    Point,
    Position,
    Sale,
    Sentence,
    Shop,
    Status,
    TextKey,
    sentence,
)
from boligradar.registers.addresses import AddressRegister
from boligradar.registers.buildings import BuildingRegister
from boligradar.registers.nature import NatureRegister
from boligradar.registers.noise import NoiseRegister
from boligradar.registers.open_water import OpenWaterRegister
from boligradar.registers.price_index import PriceIndexRegister
from boligradar.search.evaluate import score_of
from boligradar.search.fields import FIELDS, Field, Group, Subject, distance_key
from boligradar.search.market import compared_area
from boligradar.search.municipalities import MUNICIPALITIES
from boligradar.search.score import Score
from boligradar.search.search import Search
from boligradar.sources.contacts import contact_email
from boligradar.travel.nearest import Nearest


class WishPartView(BaseModel):
    """What one wish adds to the score, in points of 100."""

    field: str
    most: float
    points: float | None


class GroupScoreView(BaseModel):
    group: Group
    most: float
    points: float
    unknown: float  # points that could still come from unknown values
    parts: list[WishPartView]


def _by_group(score: Score | None) -> list[GroupScoreView]:
    views = []
    for group in Group:
        parts = [part for part in (score.parts if score else []) if part.group is group]
        if parts:
            views.append(
                GroupScoreView(
                    group=group,
                    most=sum(part.share for part in parts) * 100,
                    points=sum(part.points for part in parts) * 100,
                    unknown=sum(part.share for part in parts if part.fulfilment is None) * 100,
                    parts=[
                        WishPartView(
                            field=part.wish.field,
                            most=part.share * 100,
                            points=None if part.fulfilment is None else part.points * 100,
                        )
                        for part in parts
                    ],
                )
            )
    return views


class AmountView(BaseModel):
    label: Sentence
    amount: float | None
    needs: str | None = None  # the field without which the amount is unknown
    why_unknown: Sentence = sentence(TextKey.EMPTY)  # when no field explains it
    is_estimate: bool = False


class EstimateLineView(BaseModel):
    """One part of an estimate, in kr. per year, with the way that we calculated it."""

    label: Sentence
    yearly: float
    reason: Sentence

    @classmethod
    def all_of(cls, lines: list[Line]) -> list[EstimateLineView]:
        return [cls(label=line.label, yearly=float(line.yearly), reason=line.reason) for line in lines]


class RemarkView(BaseModel):
    """What the reader must know about the costs, and no amount can say."""

    label: Sentence
    text: Sentence
    quotes: list[str]
    is_known: bool  # whether we know the amount that it is about


class LoanTermsView(BaseModel):
    """The loan of a search, as it counts for this home."""

    type: LoanType
    term_years: int
    interest_only_years: int  # 0 means none
    rates: RateView

    @classmethod
    def of(cls, terms: LoanTerms) -> LoanTermsView:
        return cls(
            type=terms.type,
            term_years=terms.term_years,
            interest_only_years=terms.interest_only_years,
            rates=RateView.of(terms.rates),
        )


class CostsView(BaseModel):
    """What a home costs with the budget of one search. Amounts are in kr."""

    monthly: list[AmountView]
    monthly_total: float | None
    monthly_known: float
    monthly_missing: list[Sentence]
    remarks: list[RemarkView]  # what no amount can say
    maintenance: list[EstimateLineView]
    maintenance_missing: list[str]  # the fields that we did not know
    heating: list[EstimateLineView]
    heating_missing: list[str]
    owner_cost: list[EstimateLineView]  # our estimate, also when the listing states the owner cost
    loan: float | None
    purchase: list[AmountView]
    mortgage: float | None
    mortgage_share: float | None  # the most that a mortgage may cover, as a part of the price
    bank_loan: float | None
    terms: LoanTermsView
    # The payment of the loans per month after tax, in the first year. During interest-only years it counts.
    payment: float | None
    # The same once the interest-only years end. None without them.
    payment_after: float | None
    payment_changes_in: int | None  # the year in which the interest-only years end

    @classmethod
    def of(cls, costs: Costs) -> CostsView:
        monthly, financing = costs.monthly, costs.financing
        return cls(
            monthly=[
                AmountView(
                    label=part.label,
                    amount=None if part.amount is None else float(part.amount),
                    needs=part.needs or None,
                    why_unknown=part.why_unknown,
                    is_estimate=part.is_estimate,
                )
                for part in monthly.parts
            ],
            monthly_total=None if monthly.total is None else float(monthly.total),
            monthly_known=float(monthly.known),
            monthly_missing=monthly.missing,
            remarks=[
                RemarkView(label=one.label, text=one.text, quotes=list(one.quotes), is_known=one.is_known)
                for one in costs.remarks
            ],
            maintenance=EstimateLineView.all_of(costs.maintenance.lines),
            maintenance_missing=costs.maintenance.missing,
            heating=EstimateLineView.all_of(costs.heating.lines),
            heating_missing=costs.heating.missing,
            owner_cost=EstimateLineView.all_of(costs.owner_cost.lines),
            loan=float(financing.loan) if financing else None,
            purchase=[
                AmountView(label=cost.label, amount=float(cost.amount), is_estimate=True)
                for cost in (financing.costs if financing else [])
            ],
            mortgage=float(financing.mortgage) if financing else None,
            mortgage_share=float(financing.mortgage_share) if financing else None,
            terms=LoanTermsView.of(costs.terms),
            payment=float(financing.payment) if financing else None,
            payment_after=float(after)
            if financing and (after := financing.payment_after) is not None
            else None,
            payment_changes_in=costs.payment_changes_in,
            bank_loan=float(financing.bank_loan) if financing else None,
        )


class PriceView(BaseModel):
    since: datetime
    price: float | None
    status: Status
    source: str | None  # the source that states the price
    # How much the asking price went up. None also when only the source of the price is another one.
    change: float | None

    @classmethod
    def of(cls, point: PricePoint) -> PriceView:
        return cls(
            since=point.since,
            price=None if point.price is None else float(point.price),
            status=point.status,
            source=point.source,
            change=float(point.change.new - point.change.old) if point.change else None,
        )


def _main_listing(home: Home) -> Listing:
    return home.seller_listing or home.ranked[0]


class OtherListingView(BaseModel):
    """Another place where the same home is for sale."""

    source: str
    # The page of the listing. None for the entry of an index about another agent's home, because its link
    # only leads on to that agent.
    url: str | None
    is_shown: bool  # whether the source still shows it for sale
    # The stored home that it came with, when we combined that one with this home. The user can take it apart.
    combined_from: int | None

    @classmethod
    def all_of(cls, home: Home) -> list[OtherListingView]:
        main, views = _main_listing(home), []
        separable = {listing.home_id for listing in home.listings} - {main.home_id}
        for listing in home.ranked:
            if listing is main:
                continue
            views.append(
                cls(
                    source=listing.source,
                    url=listing.url if listing.own else None,
                    is_shown=listing.status is Status.FOR_SALE,
                    combined_from=listing.home_id if listing.home_id in separable else None,
                )
            )
            separable.discard(listing.home_id)
        return views


class RelatedView(BaseModel):
    """Another home that may be the same one, or that the user keeps apart."""

    id: int
    street: str
    postcode: str
    price: float | None
    sources: list[str]
    is_kept_apart: bool

    @classmethod
    def of(cls, home: Home, *, is_kept_apart: bool) -> RelatedView:
        price = home.fields.price
        return cls(
            id=home.id,
            street=home.address.street,
            postcode=home.address.postcode,
            price=None if price is None else float(price),
            sources=sorted({listing.source for listing in home.listings}),
            is_kept_apart=is_kept_apart,
        )


class MissingPageView(BaseModel):
    """Why the home is perhaps no longer for sale: the site of its seller has no page for it."""

    seller: str  # the source of the site that has no page
    since: datetime  # the first of the runs in a row without a page
    indexes: list[str]  # the indexes that still list the home

    @classmethod
    def of(cls, found: MissingPage | None) -> MissingPageView | None:
        return (
            None
            if found is None
            else cls(seller=found.seller, since=found.since, indexes=list(found.indexes))
        )


class ListingView(BaseModel):
    """Where the home is for sale: the seller's own listing, or an index's entry while we have none."""

    source: str
    url: str
    own: bool  # whether the source sells the home itself, and so has its details
    agent: str | None
    posted: date | None
    email: str | None  # of the shop that handles the sale, or of an agent with a single office
    shop: str | None  # the name of the shop that the email goes to, when we know it
    case_number: str | None  # of the selling agent, as an index shows it

    @classmethod
    def of(cls, home: Home) -> ListingView:
        listing = _main_listing(home)
        email, shop = _recipient(listing.shop, listing.agent)
        return cls(
            source=listing.source,
            url=listing.url,
            own=listing.own,
            agent=listing.agent,
            posted=home.fields.posted,
            email=email,
            shop=shop,
            case_number=next((one.case_number for one in home.ranked if one.case_number), None),
        )


def _recipient(shop: Shop | None, agent: str | None) -> tuple[str | None, str | None]:
    """The address that an email to the agent goes to, and whose it is.

    The address of the shop that handles the sale comes first. A listing whose source names no shop falls
    back to the general address of its agent: its source does so only when the agent has a single office, so
    the email never goes to the head office of a chain. A shop whose page we could not read states no
    address, and the email opens with no recipient.
    """
    if shop is not None:
        return shop.email, shop.name
    contact = contact_email(agent)
    return (contact, agent) if contact else (None, None)


class AddressView(BaseModel):
    """What the address register says, and where the home is."""

    # "not_looked_up" also when the register did not answer. Only "not_found" is an answer.
    state: Literal["found", "not_found", "not_looked_up"]
    looked_up: datetime | None
    municipality: str | None
    is_whole_building: bool  # for an apartment, whether we found its house number only
    register_name: str
    credit: str
    position: Position | None

    @classmethod
    def of(cls, home: Home) -> AddressView:
        lookup = home.address_lookup
        found = lookup.found if lookup else None
        return cls(
            state="found" if found else "not_found" if lookup else "not_looked_up",
            looked_up=lookup.looked_up if lookup else None,
            municipality=MUNICIPALITIES.get(found.municipality, found.municipality) if found else None,
            is_whole_building=home.home_type.is_shared and found is not None and found.is_house_number,
            register_name=AddressRegister.name,
            credit=AddressRegister.credit,
            position=home.position,
        )


class SinceLastSaleView(BaseModel):
    """The asking price beside the last normal sale. A share of 0.5 is 50% more than then."""

    date: date
    price: float
    difference: float
    change: float
    yearly: float | None
    market: float | None  # how much prices around the home rose in the same time
    market_until: str | None
    market_credit: str

    @classmethod
    def of(cls, found: SinceLastSale | None) -> SinceLastSaleView | None:
        if found is None:
            return None
        return cls(
            date=found.sale.date,
            price=float(found.sale.price),
            difference=float(found.difference),
            change=float(found.change),
            yearly=None if found.yearly is None else float(found.yearly),
            market=None if found.market is None else float(found.market),
            market_until=found.market_until,
            market_credit=PriceIndexRegister.credit,
        )


class StatedView(BaseModel):
    """What one source states."""

    source: str | None  # None when the user says it
    value: KnownValue
    since: datetime  # when we first read this value
    model_found_it_in: Literal["text", "photo"] | None = None  # None when the source states it in a field


# The fields for which the page also shows the values of other listings. It shows those of a register for all.
_COMPARED = ("price", "living_area")


# The registers whose values a search can use, by their part of `Surroundings`.
_REGISTER_NAMES = {
    "buildings": BuildingRegister.name,
    "noise": NoiseRegister.name,
    "nature": NatureRegister.name,
    "open_water": OpenWaterRegister.name,
}


type _Snapshots = Mapping[int, Sequence[Snapshot]]  # by listing


def stated_values(subject: Subject, snapshots: _Snapshots) -> dict[str, list[StatedView]]:
    """What the listings, the registers, their texts and the user state, by field.

    The value that counts comes first, then others that differ.
    """
    found = {}
    for key, field in subject.fields.items():
        if not field.applies_to(subject):
            continue
        views = _in_register(subject, field) if field.register else _in_fields(subject, field, snapshots)
        if field.is_fact and (fact := subject.home.facts.get(key)):
            own = StatedView(
                source=fact.source,
                value=fact.value,
                since=fact.at,
                model_found_it_in="photo" if fact.photo else "text",
            )
            if fact.source is None:
                views = [own, *(view for view in views if view.value != fact.value)]
            elif field.is_from_model(subject):
                views = [own, *views]
            elif not views or views[0].value != fact.value:
                views = [*views, own]
        if views:
            found[key] = views
    return found


def _in_register(subject: Subject, field: Field) -> list[StatedView]:
    """A value that only a public register gives."""
    known = plain(field.registered(subject))
    if field.register is None or known is None:
        return []
    answer = getattr(subject.home.surroundings, field.register)
    return [StatedView(source=_REGISTER_NAMES[field.register], value=known, since=answer.looked_up)]


def _in_fields(subject: Subject, field: Field, snapshots: _Snapshots) -> list[StatedView]:
    """A value from the fields of the listings, or of the registers that know the same facts."""
    home, read = subject.home, field.stated
    if read is None or (value := read(home.fields)) is None:
        return []
    views: list[StatedView] = []
    for listing in home.ranked:
        stated = read(listing.fields)
        is_shown = not views and stated == value
        differs = field.key in _COMPARED and stated is not None and stated != value
        since = stated_since(snapshots.get(listing.id, ()), read)
        if since and (is_shown or differs):
            views.append(StatedView(source=listing.source, value=plain(stated), since=since))
    for facts in home.registered:
        registered = read(facts.fields)
        if registered is not None and (not views or registered != value):
            views.append(
                StatedView(source=facts.register_name, value=plain(registered), since=facts.looked_up)
            )
    return views


class NeighbourView(BaseModel):
    """A home that a price is compared with."""

    id: int
    street: str
    postcode: str
    city: str
    home_type: HomeType
    area: float  # the living area, or the size of a plot
    price_per_m2: float


def _neighbours(subject: Subject) -> dict[str, list[NeighbourView]]:
    """The homes behind each comparison, by field. The lowest price per m² comes first."""
    has_building = subject.home.home_type.has_building
    price_per_m2 = FIELDS["price_per_m2" if has_building else "plot_price_per_m2"]
    return {
        key: [
            NeighbourView(
                id=other.id,
                **other.address.model_dump(),
                home_type=other.home_type,
                area=float(area),
                price_per_m2=float(price),
            )
            for other in subject.market.compare(subject.home, field.compared_with).others
            # The market compares only homes that have both.
            if (area := compared_area(other)) is not None
            and isinstance(price := price_per_m2.read(Subject(other, subject.today)), Decimal)
        ]
        for key, field in subject.fields.items()
        if field.compared_with
    }


class ParkingView(BaseModel):
    """One garage or carport."""

    kind: ParkingKind
    area: float | None  # what a listing or a register states
    is_stated: bool  # whether a listing or a register states it. Otherwise only the text names it.
    facts: list[FactView]  # what the text says about it

    @classmethod
    def all_of(cls, home: Home) -> list[ParkingView]:
        """One list from the fields and the text.

        We join them only when both have the same number of a kind. Otherwise we cannot tell which one the
        text means, so both show.
        """
        views = []
        for kind in ParkingKind:
            stated = [one for one in home.fields.covered_parking or () if one.kind is kind]
            read = [
                one
                for one in home.read_parking
                if (one.kind.value == "closed") is (kind is ParkingKind.GARAGE)
            ]
            is_same = len(stated) == len(read)
            views += [
                cls(
                    kind=kind,
                    area=None if one.area is None else float(one.area),
                    is_stated=True,
                    facts=parking_facts(read[at]) if is_same else [],
                )
                for at, one in enumerate(stated)
            ]
            if not is_same:
                views += [
                    cls(kind=kind, area=None, is_stated=False, facts=parking_facts(one)) for one in read
                ]
        return views


class NearPlaceView(BaseModel):
    """The nearest place of a kind."""

    field: str  # the field with the distance
    name: str  # empty when the map has none
    km: float
    walk: float | None  # minutes. None when the distance is a straight line.
    bike: float | None
    ferry: bool  # whether the way has one
    point: Point | None  # For an area, the nearest spot of its edge. None when the home lies in it.

    @classmethod
    def all_of(cls, places: Nearest, by_bike: Mapping[PlaceKind, float]) -> list[NearPlaceView]:
        return [
            cls(
                field=distance_key(kind),
                name=place.name,
                km=round(place.km, 2),
                walk=place.minutes,
                bike=by_bike.get(kind),
                ferry=place.ferry,
                point=place.point,
            )
            for kind, place in places.items()
            if place
        ]


class HouseView(HomeView):
    covered_parking: list[ParkingView]
    score: ScoreView | None
    score_groups: list[GroupScoreView]
    assessments: list[Assessment]  # The newest first.
    failures: list[FailureView]
    costs: CostsView
    listing: ListingView
    other_listings: list[OtherListingView]  # where else the home is for sale
    related: list[RelatedView]  # homes that may be the same one, or that the user keeps apart
    address: AddressView
    surroundings: SurroundingsView
    near: list[NearPlaceView]
    travel: TravelView | None  # None without trips, or when we do not know them yet
    photos: list[Photo]  # of the first listing that has any. The browser gets them from their site.
    reading: ReadingView  # what a model read in the listing texts
    documents: list[DocumentView]
    is_calculating: bool  # Some distances follow. So ask again.
    missing_page: MissingPageView | None  # why the home is perhaps no longer for sale
    # The value that counts, then values that differ: of other listings for price and living area, and of the
    # registers for every field. Calculated fields are not in it.
    stated: dict[str, list[StatedView]]
    # The states of rooms that do not fit the year in which a text says the room was renewed: the key of each
    # state, with the key of its year.
    not_fitting: dict[str, str]
    neighbours: dict[str, list[NeighbourView]]  # the homes behind each of `comparisons`
    prices: list[PriceView]
    sales: list[Sale]  # the earlier ones, with the newest first
    since_last_sale: SinceLastSaleView | None
    notes: Notes
    news: list[ChangeView]

    @classmethod
    def build(
        cls,
        search: Search,
        subject: Subject,
        costs: Costs,
        assessments: list[Assessment],
        snapshots: Mapping[int, Sequence[Snapshot]],  # by listing
        notes: Notes,
        sales: list[Sale],
        news: Sequence[Change],
        related: list[RelatedView],
        near: list[NearPlaceView],
        travel: TravelView | None,
        photos: list[Photo],
        reading: ReadingView,
        documents: list[DocumentView],
        *,
        is_calculating: bool,
    ) -> HouseView:
        score, home = score_of(search, subject), subject.home
        return cls(
            **HomeView.of(subject).model_dump(),
            covered_parking=ParkingView.all_of(home),
            score=ScoreView.of(score),
            score_groups=_by_group(score),
            assessments=assessments,
            failures=FailureView.all_of(search, subject),
            costs=CostsView.of(costs),
            listing=ListingView.of(home),
            other_listings=OtherListingView.all_of(home),
            related=related,
            address=AddressView.of(home),
            surroundings=SurroundingsView.of(home),
            near=near,
            travel=travel,
            photos=photos,
            reading=reading,
            documents=documents,
            is_calculating=is_calculating,
            missing_page=MissingPageView.of(home.perhaps_gone),
            stated=stated_values(subject, snapshots),
            not_fitting=_not_fitting(home, subject.today.year),
            neighbours=_neighbours(subject),
            prices=[PriceView.of(point) for point in price_history(timeline(home, snapshots))],
            sales=sales,
            since_last_sale=SinceLastSaleView.of(since_last_sale(home, sales, subject.today)),
            notes=notes,
            news=[ChangeView.of(change) for change in news],
        )


def _not_fitting(home: Home, this_year: int) -> dict[str, str]:
    facts = home.facts
    return {
        state: year
        for state, year in RENEWED_IN.items()
        if state in facts and year in facts and does_not_fit(facts[state].value, facts[year].value, this_year)
    }
