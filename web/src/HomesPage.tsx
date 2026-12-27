import { useQueries } from "@tanstack/react-query";
import { useState, type CSSProperties } from "react";

import { houseQuery, type Field, type House, type StoredSearch } from "./api";
import { likeness, sectionsOf, type RowSection } from "./besideRows";
import { ASKING_PRICES } from "./comparison";
import { RemoveButton } from "./editor/RemoveButton";
import { Failures } from "./Failures";
import { HOME_TYPE_NAMES, STATUS_NAMES } from "./format";
import { MOST_PICKS } from "./picks";
import { useShortcuts } from "./shortcuts";

interface Props {
  search: StoredSearch;
  /** The homes in the address of the page. */
  ids: number[];
  fields: Map<string, Field>;
  onChange: (ids: number[]) => void;
  onBack: () => void;
  onOpen: (home: number) => void;
}

/** Single homes beside each other. It says where they differ, and leaves it to the user which one is better. */
export function HomesPage({ search, ids, fields, onChange, onBack, onOpen }: Props) {
  const [hidesEqual, setHidesEqual] = useState(false);
  useShortcuts({ Escape: onBack });
  const asked = ids.slice(0, MOST_PICKS);
  const answers = useQueries({ queries: asked.map((id) => houseQuery(search.id, id)) });
  const found = answers.flatMap(({ data }) => data ?? []);
  // Two picked homes can turn out to be one home, which then has one column.
  const houses = found.filter((house, at) => found.findIndex(({ id }) => id === house.id) === at);
  const isLoading = answers.some(({ isPending }) => isPending);
  const lost = asked.filter((_, at) => answers[at]?.error);
  const take = (house: House) => {
    onChange(asked.filter((_, at) => answers[at]?.data?.id !== house.id));
  };
  const sections = sectionsOf(houses, fields);
  const equal = sections.flatMap(({ rows }) => rows).filter((row) => likeness(row) === "equal").length;
  const isComparing = houses.length > 1;
  return (
    <main className="beside-page">
      <div className="row tools">
        <button onClick={onBack}>Back</button>
        <h1>
          {houses.length} {houses.length === 1 ? "home" : "homes"} side by side
        </h1>
        {isComparing && (
          <button
            aria-pressed={hidesEqual}
            disabled={equal === 0}
            onClick={() => {
              setHidesEqual(!hidesEqual);
            }}
          >
            {equal === 1 ? "Hide the row that is equal" : `Hide the ${equal} rows that are equal`}
          </button>
        )}
        <button
          onClick={() => {
            onChange([]);
          }}
        >
          Clear
        </button>
      </div>
      {!isLoading && houses.length < 2 && (
        <p>Pick 2 to {MOST_PICKS} homes in the list, in the table, on the map or on the page of a home.</p>
      )}
      {found.length > houses.length && (
        <p role="status">Some of the picked homes turned out to be the same home. It has one column.</p>
      )}
      {lost.length > 0 && (
        <p role="alert">
          Cannot open {lost.length === 1 ? "one of the homes" : `${lost.length} of the homes`}.{" "}
          <button
            className="link"
            onClick={() => {
              onChange(asked.filter((id) => !lost.includes(id)));
            }}
          >
            Take away
          </button>
        </p>
      )}
      {houses.length > 0 && (
        <div className="scroll">
          <table className="beside" style={{ "--homes": houses.length } as CSSProperties}>
            <thead>
              <tr>
                <td />
                {houses.map((house) => (
                  <th key={house.id} scope="col">
                    <HomeHead house={house} fields={fields} onOpen={onOpen} onRemove={take} />
                  </th>
                ))}
              </tr>
            </thead>
            {sections.map((section) => (
              <SectionRows
                key={section.title}
                section={section}
                width={houses.length + 1}
                isComparing={isComparing}
                hidesEqual={hidesEqual && isComparing}
              />
            ))}
          </table>
        </div>
      )}
      {houses.length > 0 && (
        <p>
          <small>
            The price beside other homes: {ASKING_PRICES} The page of a home shows which homes these are.
          </small>
        </p>
      )}
    </main>
  );
}

interface HeadProps {
  house: House;
  fields: Map<string, Field>;
  onOpen: (home: number) => void;
  onRemove: (house: House) => void;
}

function HomeHead({ house, fields, onOpen, onRemove }: HeadProps) {
  return (
    <>
      <span className="card-head">
        <button
          className="link"
          onClick={() => {
            onOpen(house.id);
          }}
        >
          {house.street}
        </button>
        <RemoveButton
          label={`Take away ${house.street}`}
          onRemove={() => {
            onRemove(house);
          }}
        />
      </span>
      <small>
        {house.postcode} {house.city}, {HOME_TYPE_NAMES[house.home_type].toLowerCase()}
      </small>
      {house.status !== "for_sale" && (
        <span className="tag gone">{STATUS_NAMES[house.status] ?? house.status}</span>
      )}
      <Failures failures={house.failures} fields={fields} />
    </>
  );
}

interface SectionProps {
  section: RowSection;
  width: number;
  isComparing: boolean;
  hidesEqual: boolean;
}

function SectionRows({ section, width, isComparing, hidesEqual }: SectionProps) {
  const rows = section.rows.filter((row) => !hidesEqual || likeness(row) !== "equal");
  if (rows.length === 0) return null;
  return (
    <tbody>
      <tr className="group-row">
        <th colSpan={width} scope="rowgroup">
          <h2>{section.title}</h2>
        </th>
      </tr>
      {rows.map((row) => {
        const isDifferent = isComparing && likeness(row) === "different";
        return (
          <tr key={row.label} className={isDifferent ? "different" : undefined}>
            <th scope="row">
              {row.label}
              {isDifferent && <span className="visually-hidden">, the homes differ</span>}
            </th>
            {row.cells.map((cell, at) => (
              <td key={at}>{cell.content}</td>
            ))}
          </tr>
        );
      })}
      {section.text && (
        <tr className="group-row">
          <td colSpan={width}>
            <small>{section.text}</small>
          </td>
        </tr>
      )}
    </tbody>
  );
}
