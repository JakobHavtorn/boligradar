import { ArrowLeft, ChevronLeft, ChevronRight } from "lucide-react";
import { useEvaluation, useHouse, type Field, type House, type StoredSearch } from "./api";
import { Failures } from "./Failures";
import { formatDate, sourceName } from "./format";
import { useNoteBook } from "./noteBook";
import { homeParts } from "./homeParts";
import { KeyFacts } from "./KeyFacts";
import { PageParts } from "./PageContents";
import { NewsTags } from "./NewsTags";
import { PhotoSection } from "./PhotoSection";
import { PickButton } from "./PickControls";
import type { Picks } from "./picks";
import type { ListPlace } from "./place";
import { RedFlagMarks } from "./RedFlags";
import { ScoreBar } from "./ScoreBar";
import { useShortcuts } from "./shortcuts";
import { StarButton, TagRow } from "./TagControls";
import { useTags, type Tags } from "./tags";
import { texts } from "./texts";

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
  const tags = useTags();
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
    f: () => {
      if (home) tags.toggleFavourite(home.id);
    },
  });
  return (
    <main className="house home-page">
      <div className="row tools">
        <button className="first" onClick={onBack}>
          <ArrowLeft /> Back
        </button>
        {home && <StarButton home={home} tags={tags} />}
        {home && <PickButton home={home} picks={picks} />}
        {at >= 0 && (
          <small>
            Number {at + 1} of {order.length}
          </small>
        )}
        <button disabled={!previous} onClick={previous}>
          <ChevronLeft /> Previous
        </button>
        <button disabled={!next} onClick={next}>
          Next <ChevronRight />
        </button>
      </div>
      {error && <p role="alert">Cannot open this home. {error.message}</p>}
      {home && (
        <Sections
          key={home.id}
          search={search}
          house={home}
          fields={fields}
          tags={tags}
          onLabel={onLabel}
          onOpen={onOpen}
        />
      )}
    </main>
  );
}

type SectionsProps = Pick<Props, "search" | "fields" | "onLabel" | "onOpen"> & { house: House; tags: Tags };

function Sections({ search, house, fields, tags, onLabel, onOpen }: SectionsProps) {
  const notes = useNoteBook(house);
  return (
    <PageParts
      head={
        <>
          <Head house={house} fields={fields} tags={tags} />
          <PhotoSection house={house} />
          <KeyFacts house={house} fields={fields} />
        </>
      }
      parts={homeParts({ search, house, fields, notes, onLabel, onOpen })}
    />
  );
}

function Head({ house, fields, tags }: { house: House; fields: Map<string, Field>; tags: Tags }) {
  return (
    <div className="house-head">
      <div>
        <h1>{house.street}</h1>
        <p>
          {house.postcode} {house.city}, {texts().homeTypes[house.home_type].toLowerCase()}
          {house.status !== "for_sale" && `, ${texts().statuses[house.status] ?? house.status}`}
        </p>
      </div>
      {house.score && <ScoreBar score={house.score} />}
      <RedFlagMarks flags={house.red_flags} />
      <NewsTags news={house.news} />
      <TagRow home={house} tags={tags} />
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
