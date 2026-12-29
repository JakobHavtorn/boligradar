import type { Field, House, StoredSearch } from "./api";
import { AddressSection } from "./AddressSection";
import { AskSection } from "./AskSection";
import { AssessmentSection } from "./AssessmentSection";
import { ComparisonSection } from "./ComparisonSection";
import { CostSection, monthlyTotal } from "./CostSection";
import { DocumentSection } from "./DocumentSection";
import { formatNumber } from "./format";
import { HomeFacts } from "./HomeFacts";
import { LandSection } from "./LandSection";
import { ListingSection } from "./ListingSection";
import { NeighbourhoodSection } from "./NeighbourhoodSection";
import type { NoteBook } from "./noteBook";
import { NoteSection } from "./NoteSection";
import type { PagePart } from "./PageContents";
import { PriceHistory } from "./PriceHistory";
import { ReadingSection } from "./ReadingSection";
import { risksOf } from "./risks";
import { SalesSection } from "./SalesSection";
import { ScoreDetails } from "./ScoreDetails";
import { SurroundingsSection } from "./SurroundingsSection";
import { placeOf } from "./travel";
import { upperFirst } from "./unknown";
import { ValuationSection } from "./ValuationSection";
import { ViewingSection } from "./ViewingSection";

interface Props {
  search: StoredSearch;
  house: House;
  fields: Map<string, Field>;
  notes: NoteBook;
  onLabel: () => void;
  onOpen: (home: number) => void;
}

/** The parts of the page of a home, in the order in which a person looks for them. Each fact stands in one part. */
export const homeParts = ({ search, house, fields, notes, onLabel, onOpen }: Props): PagePart[] => [
  {
    id: "the-home",
    name: "The home",
    short: describeHome(house),
    body: <HomeFacts house={house} fields={fields} />,
  },
  {
    id: "risks",
    name: "Risks and rules",
    short: <RiskCount house={house} />,
    body: <SurroundingsSection house={house} />,
  },
  {
    id: "costs",
    name: "Costs",
    short: `${upperFirst(monthlyTotal(house))} a month`,
    body: (
      <div className="columns">
        <div className="stacked">
          <CostSection home={house} fields={fields} />
          <SalesSection house={house} />
        </div>
        <div className="stacked">
          <ComparisonSection house={house} fields={fields} onOpen={onOpen} />
          <PriceHistory house={house} />
          <ValuationSection house={house} />
        </div>
      </div>
    ),
  },
  {
    id: "neighbourhood",
    name: "Neighbourhood",
    short: describeNearest(house, fields),
    body: <NeighbourhoodSection search={search.id} house={house} fields={fields} />,
  },
  {
    id: "assessment",
    name: "Assessment",
    short: describeAssessments(house),
    body: (
      <div className="columns">
        <div className="stacked">
          <AssessmentSection search={search.id} house={house} />
          <NoteSection house={house} book={notes} />
        </div>
        <ScoreDetails house={house} fields={fields} wishes={search.search.wishes} />
      </div>
    ),
  },
  {
    id: "ask-and-prepare",
    name: "Ask and prepare",
    short: "The model, and a viewing",
    body: (
      <div className="columns">
        <AskSection search={search.id} house={house} fields={fields} notes={notes} />
        <ViewingSection search={search.id} house={house} notes={notes} />
      </div>
    ),
  },
  {
    id: "documents",
    name: "Documents",
    short: countOf(house.documents.length, "document"),
    body: <DocumentSection house={house} />,
  },
  {
    id: "sources",
    name: "Sources",
    short: "Listings, texts, address",
    body: (
      <div className="columns">
        <ReadingSection house={house} fields={fields} onLabel={onLabel} />
        <div className="stacked">
          <ListingSection search={search.id} house={house} />
          <AddressSection house={house} />
          <LandSection house={house} />
        </div>
      </div>
    ),
  },
];

const countOf = (count: number, noun: string) =>
  count === 0 ? `No ${noun} yet` : `${count} ${noun}${count === 1 ? "" : "s"}`;

function describeHome({ values }: House): string {
  const { living_area: area, plot_size: plot, build_year: built } = values;
  const size = area ?? plot;
  return [typeof size === "number" && `${formatNumber(size)} m²`, built != null && `from ${built}`]
    .filter(Boolean)
    .join(", ");
}

function RiskCount({ house }: { house: House }) {
  const warnings = house.red_flags.length;
  const unknown = risksOf(house).filter(({ state }) => state === "unknown").length;
  return (
    <>
      {warnings > 0 && <span className="warned">{countOf(warnings, "warning")}</span>}
      {warnings > 0 && unknown > 0 && ", "}
      {unknown > 0 && <span className="unknown">{unknown} not known</span>}
      {warnings + unknown === 0 && "No warnings"}
    </>
  );
}

function describeNearest({ near, travel }: House, fields: Map<string, Field>): string {
  const weekly = travel?.trips.reduce((total, trip) => total + trip.weekly, 0);
  if (weekly) return `${formatNumber(Math.round(weekly))} min of trips a week`;
  const nearest = near.filter(({ walk }) => walk !== null).toSorted((one, other) => one.km - other.km)[0];
  if (!nearest) return "Distances";
  const field = fields.get(nearest.field);
  return `${field ? upperFirst(placeOf(field)) : nearest.name}, ${formatNumber(nearest.km)} km`;
}

function describeAssessments({ assessments, score }: House): string {
  const points = score?.points == null ? "" : `Scores ${Math.round(score.points)}, `;
  const count = countOf(assessments.length, "assessment");
  return points ? points + count.toLowerCase() : count;
}
