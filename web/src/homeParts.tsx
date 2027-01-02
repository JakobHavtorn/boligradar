import type { Field, House, StoredSearch } from "./api";
import { AddressSection } from "./AddressSection";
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
import { texts } from "./texts";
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
    name: texts().home.parts.names.theHome,
    short: describeHome(house),
    body: <HomeFacts house={house} fields={fields} />,
  },
  {
    id: "risks",
    name: texts().home.parts.names.risks,
    short: <RiskCount house={house} />,
    body: <SurroundingsSection house={house} />,
  },
  {
    id: "costs",
    name: texts().home.parts.names.costs,
    short: `${upperFirst(monthlyTotal(house))} ${texts().home.costs.aMonth}`,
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
    name: texts().home.parts.names.neighbourhood,
    short: describeNearest(house, fields),
    body: <NeighbourhoodSection search={search.id} house={house} fields={fields} />,
  },
  {
    id: "assessment",
    name: texts().home.parts.names.assessment,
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
    id: "viewing",
    name: texts().home.parts.names.viewing,
    short: texts().home.parts.viewingShort,
    body: <ViewingSection search={search.id} house={house} notes={notes} />,
  },
  {
    id: "documents",
    name: texts().home.parts.names.documents,
    short: texts().home.parts.counts.documents(house.documents.length),
    body: <DocumentSection house={house} />,
  },
  {
    id: "sources",
    name: texts().home.parts.names.sources,
    short: texts().home.parts.sourcesShort,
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

function describeHome({ values }: House): string {
  const { living_area: area, plot_size: plot, build_year: built } = values;
  const size = area ?? plot;
  return [
    ...(typeof size === "number" ? [`${formatNumber(size)} m²`] : []),
    ...(built != null ? [texts().home.parts.builtIn(String(built))] : []),
  ].join(", ");
}

function RiskCount({ house }: { house: House }) {
  const words = texts().home.parts;
  const warnings = house.red_flags.length;
  const unknown = risksOf(house).filter(({ state }) => state === "unknown").length;
  return (
    <>
      {warnings > 0 && <span className="warned">{words.counts.warnings(warnings)}</span>}
      {warnings > 0 && unknown > 0 && ", "}
      {unknown > 0 && <span className="unknown">{words.notKnown(unknown)}</span>}
      {warnings + unknown === 0 && words.noWarnings}
    </>
  );
}

function describeNearest({ near, travel }: House, fields: Map<string, Field>): string {
  const words = texts().home.parts;
  const weekly = travel?.trips.reduce((total, trip) => total + trip.weekly, 0);
  if (weekly) return words.minutesOfTrips(formatNumber(Math.round(weekly)));
  const nearest = near.filter(({ walk }) => walk !== null).toSorted((one, other) => one.km - other.km)[0];
  if (!nearest) return words.distances;
  const field = fields.get(nearest.field);
  return `${field ? upperFirst(placeOf(field)) : nearest.name}, ${formatNumber(nearest.km)} km`;
}

function describeAssessments({ assessments, score }: House): string {
  const words = texts().home.parts;
  const points = score?.points == null ? "" : words.scoresWith(String(Math.round(score.points)));
  const count = words.counts.assessments(assessments.length);
  return points ? points + count.toLowerCase() : count;
}
