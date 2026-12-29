import { useEvaluation, useHouse, type Field, type House, type StoredSearch } from "./api";
import { AddressSection } from "./AddressSection";
import { AssessmentSection } from "./AssessmentSection";
import { AskSection } from "./AskSection";
import { ComparisonSection } from "./ComparisonSection";
import { CostSection } from "./CostSection";
import { Failures } from "./Failures";
import { DocumentSection } from "./DocumentSection";
import { FieldTable } from "./FieldTable";
import { FieldValue } from "./FieldValue";
import { formatDate, HOME_TYPE_NAMES, sourceName, STATUS_NAMES } from "./format";
import { ListingSection } from "./ListingSection";
import { HomeMap } from "./map/HomeMap";
import { NearSection } from "./NearSection";
import { NoteSection } from "./NoteSection";
import { useNoteBook } from "./noteBook";
import { NewsTags } from "./NewsTags";
import { PhotoSection } from "./PhotoSection";
import { PickButton } from "./PickControls";
import type { Picks } from "./picks";
import type { ListPlace } from "./place";
import { OtherValues } from "./OtherValues";
import { PriceHistory } from "./PriceHistory";
import { RedFlagList } from "./RedFlags";
import { ParkingSection } from "./ParkingSection";
import { ReadingSection } from "./ReadingSection";
import { SalesSection } from "./SalesSection";
import { ScoreBar } from "./ScoreBar";
import { ScoreDetails } from "./ScoreDetails";
import { useShortcuts } from "./shortcuts";
import { PropertySection } from "./PropertySection";
import { SurroundingsSection } from "./SurroundingsSection";
import { ViewingSection } from "./ViewingSection";

interface Props {
  /** The search that the user looks from. Its budget decides the loan, and its order the next home. */
  search: StoredSearch;
  id: number;
  fields: Map<string, Field>;
  place: ListPlace;
  picks: Picks;
  onBack: () => void;
  onMove: (home: number, index: number) => void;
  onLabel: () => void;
  /** Opens a home that may not be in the list. */
  onOpen: (home: number) => void;
}

export function HomePage({ search, id, fields, place, picks, onBack, onMove, onLabel, onOpen }: Props) {
  const { data: home, error } = useHouse(search.id, id);
  const { data: evaluation } = useEvaluation(search.id, search.search, place.rows, place.show);
  const order = evaluation?.order ?? [];
  const at = order.indexOf(id);
  const step = (by: number) => {
    const next = at < 0 ? undefined : order[at + by];
    return next === undefined
      ? undefined
      : () => {
          onMove(next, at + by);
        };
  };
  const [previous, next] = [step(-1), step(1)];
  useShortcuts({
    Escape: onBack,
    ArrowLeft: previous,
    k: previous,
    ArrowRight: next,
    j: next,
    x: () => {
      if (home) picks.toggle(home.id);
    },
  });
  return (
    <main className="house">
      <div className="row tools">
        <button className="first" onClick={onBack}>
          Back
        </button>
        {home && <PickButton home={home} picks={picks} />}
        {at >= 0 && (
          <small>
            Number {at + 1} of {order.length}
          </small>
        )}
        <button disabled={!previous} onClick={previous}>
          Previous
        </button>
        <button disabled={!next} onClick={next}>
          Next
        </button>
      </div>
      {error && <p role="alert">Cannot open this home. {error.message}</p>}
      {home && <Sections search={search} house={home} fields={fields} onLabel={onLabel} onOpen={onOpen} />}
    </main>
  );
}

type SectionsProps = Pick<Props, "search" | "fields" | "onLabel" | "onOpen"> & { house: House };

function Sections({ search, house, fields, onLabel, onOpen }: SectionsProps) {
  const notes = useNoteBook(house);
  return (
    <>
      <Head house={house} fields={fields} />
      <PhotoSection key={`photos ${house.id}`} house={house} />
      <div className="columns">
        <div>
          <AskSection
            key={`ask ${house.id}`}
            search={search.id}
            house={house}
            fields={fields}
            notes={notes}
          />
          <ViewingSection key={`viewing ${house.id}`} search={search.id} house={house} notes={notes} />
          <CostSection home={house} fields={fields} />
          <ComparisonSection house={house} fields={fields} onOpen={onOpen} />
          <ReadingSection house={house} fields={fields} onLabel={onLabel} />
          <DocumentSection key={`documents ${house.id}`} house={house} />
          <ParkingSection house={house} />
          <NoteSection key={`notes ${house.id}`} house={house} book={notes} />
          <ListingSection search={search.id} house={house} />
          <PriceHistory house={house} />
          <SalesSection key={`sales ${house.id}`} house={house} />
          <PropertySection house={house} />
          <NearSection search={search.id} house={house} fields={fields} />
          <SurroundingsSection house={house} />
          <AddressSection house={house} />
          <HomeMap search={search.id} house={house} />
        </div>
        <div>
          <AssessmentSection key={`assessment ${house.id}`} search={search.id} house={house} />
          <ScoreDetails house={house} fields={fields} wishes={search.search.wishes} />
          <FieldTable house={house} fields={fields} />
        </div>
      </div>
    </>
  );
}

function Head({ house, fields }: { house: House; fields: Map<string, Field> }) {
  const price = fields.get("price");
  return (
    <div className="house-head">
      <div>
        <h1>{house.street}</h1>
        <p>
          {house.postcode} {house.city}, {HOME_TYPE_NAMES[house.home_type].toLowerCase()}
        </p>
      </div>
      <p className="asking-price">
        {price && <FieldValue field={price} home={house} />}
        {house.status !== "for_sale" && <small> {STATUS_NAMES[house.status] ?? house.status}</small>}
        {price && <OtherValues field={price} house={house} />}
      </p>
      {house.score && <ScoreBar score={house.score} />}
      <RedFlagList flags={house.red_flags} />
      <NewsTags news={house.news} />
      <Failures failures={house.failures} fields={fields} />
      <Seller house={house} />
    </div>
  );
}

/** Who sells the home, with the link to the listing. */
function Seller({ house }: { house: House }) {
  const { listing, is_read } = house;
  const source = sourceName(listing.source);
  const posted = listing.posted ? `, for sale since ${formatDate(listing.posted)}` : "";
  const link = (text: string, url = listing.url) => (
    <a href={url} target="_blank" rel="noreferrer">
      {text}
    </a>
  );
  if (listing.own) {
    return (
      <p>
        {source} sells this home{posted}. {!is_read && "We have not read its latest listing. "}
        {link("See the listing with photos")}
      </p>
    );
  }
  return (
    <p>
      {listing.agent ?? "Another agent"} sells this home{posted}. {source} shows only the basic fields. The
      details and the photos are on that agent&apos;s site, and we have not read them.{" "}
      {link("Search for the listing", listingSearch(house))} or {link(`try ${source}'s link`)}, which can
      fail.
    </p>
  );
}

/** A web search for the listing. The links that an index gives to other agents' homes do not always work. */
function listingSearch({ street, postcode, city, listing }: House): string {
  const words = [`"${street}"`, postcode, city, listing.agent ?? "", "til salg"];
  return `https://www.google.com/search?${new URLSearchParams({ q: words.filter(Boolean).join(" ") })}`;
}
