import { PenLine, Plus } from "lucide-react";
import { useEffect, useRef } from "react";

import type { Catalogue, Evaluation, Field, HomeType, Limit, Region, Search } from "../api";
import { FieldOptions } from "../FieldOptions";
import { HOME_TYPES } from "../format";
import { freeName, isNameFree } from "../names";
import { isLessBetter } from "../wishes";
import { AddMenu } from "./AddMenu";
import { BudgetSection } from "./BudgetSection";
import { DescribeBox } from "./DescribeBox";
import { downloadSearch } from "./download";
import { LimitBox } from "./LimitBox";
import { OwnQuestionSection } from "./OwnQuestionSection";
import { RegionBox } from "./RegionBox";
import { Section } from "./Section";
import { TextField } from "./TextField";
import { TravelSection } from "./TravelSection";
import { WishSection } from "./WishSection";
import { texts } from "../texts";

interface Props {
  search: Search;
  fields: Map<string, Field>;
  catalogue: Catalogue;
  evaluation: Evaluation | undefined;
  onChange: (search: Search) => void;
  onCopy: () => void;
  onDelete: () => void;
  onDone: () => void;
  /** Go to the map to draw a new region, or the shape of the region at this place. */
  onDraw: (at: number | null) => void;
}

export function SearchEditor(props: Props) {
  const { search, fields, catalogue, evaluation, onChange, onCopy, onDelete, onDone, onDraw } = props;
  const editor = useRef<HTMLElement>(null);
  const focusNext = useRef<string | null>(null);

  // A new box takes the focus, so that the user can type its value at once.
  useEffect(() => {
    if (!focusNext.current) return;
    const box = [...(editor.current?.querySelectorAll(focusNext.current) ?? [])].at(-1);
    const first = box?.querySelector("input") ?? box?.querySelector<HTMLElement>("button:not(.remove)");
    first?.focus();
    focusNext.current = null;
  });

  const setRegions = (regions: Region[]) => {
    onChange({ ...search, regions });
  };
  const setLimits = (must: Limit[]) => {
    onChange({ ...search, must });
  };
  const toggleType = (type: HomeType) => {
    const chosen = HOME_TYPES.filter((one) => search.home_types.includes(one) !== (one === type));
    // A search always has a type. So the last one stays, and the button says why.
    if (chosen.length > 0) onChange({ ...search, home_types: chosen });
  };
  const isOnly = (type: HomeType) => search.home_types.length === 1 && search.home_types.includes(type);
  const hasAddresses = search.travel.places.some((place) => place.point !== null);
  const count = evaluation?.order.length ?? 0;
  return (
    <main className="editor" ref={editor}>
      <div className="editor-head">
        <TextField
          label="Name of the search"
          className="search-name"
          value={search.name}
          isValid={(name) => name !== ""}
          onChange={(name) => {
            onChange({ ...search, name });
          }}
        />
        <div className="row" role="group" aria-label="Home types">
          {HOME_TYPES.map((type) => (
            <button
              key={type}
              aria-pressed={search.home_types.includes(type)}
              title={isOnly(type) ? "A search needs at least one type" : undefined}
              onClick={() => {
                toggleType(type);
              }}
            >
              {texts().homeTypes[type]}
            </button>
          ))}
        </div>
        <div className="row">
          <button onClick={onCopy}>Copy</button>
          <button
            onClick={() => {
              downloadSearch(search);
            }}
          >
            Export
          </button>
          <button onClick={onDelete}>Delete</button>
          {hasAddresses && <small>The exported file holds the addresses of your places.</small>}
        </div>
        <button className="primary done" onClick={onDone}>
          Show {count === 1 ? "1 home" : `${count} homes`}
        </button>
      </div>

      <DescribeBox search={search} fields={fields} onChange={onChange} />

      <Section
        title="Regions"
        text={
          search.regions.length
            ? "A home in any region counts."
            : "Without a region, every collected home counts."
        }
        action={
          <span className="row">
            <button
              onClick={() => {
                onDraw(null);
              }}
            >
              <PenLine /> Draw a region
            </button>
            <button
              onClick={() => {
                focusNext.current = ".regions .box";
                setRegions([
                  ...search.regions,
                  { name: freeName(search.regions), postcodes: [], municipalities: [], drawing: null },
                ]);
              }}
            >
              <Plus /> Add a region
            </button>
          </span>
        }
      >
        <div className="boxes regions">
          {search.regions.map((region, index) => (
            <RegionBox
              key={index}
              region={region}
              municipalities={catalogue.municipalities}
              homes={evaluation?.regions[index]}
              isNameFree={(name) => isNameFree(search.regions, name, index)}
              onDraw={() => {
                onDraw(index);
              }}
              onChange={(changed) => {
                setRegions(search.regions.with(index, changed));
              }}
              onRemove={() => {
                setRegions(search.regions.toSpliced(index, 1));
              }}
            />
          ))}
        </div>
      </Section>

      <BudgetSection
        budget={search.budget}
        defaults={catalogue.loan}
        fields={fields}
        evaluation={evaluation}
        onChange={(budget) => {
          onChange({ ...search, budget });
        }}
      />

      <TravelSection
        travel={search.travel}
        people={catalogue.people}
        onChange={(travel) => {
          onChange({ ...search, travel });
        }}
        onAdd={(selector) => {
          focusNext.current = selector;
        }}
      />

      <Section
        title="Must have"
        text="A home outside a limit is hidden."
        action={
          <AddMenu
            label="Add a limit"
            onAdd={(key) => {
              const field = fields.get(key);
              if (!field) return;
              focusNext.current = ".limits .box";
              setLimits([...search.must, newLimit(field)]);
            }}
          >
            <FieldOptions fields={[...fields.values()]} />
          </AddMenu>
        }
      >
        <div className="boxes limits">
          {search.must.map((limit, index) => {
            const field = fields.get(limit.field);
            return (
              field && (
                <LimitBox
                  key={index}
                  field={field}
                  limit={limit}
                  effect={evaluation?.limits[index]}
                  distribution={evaluation?.distributions[limit.field]}
                  onChange={(changed) => {
                    setLimits(search.must.with(index, changed));
                  }}
                  onRemove={() => {
                    setLimits(search.must.toSpliced(index, 1));
                  }}
                />
              )
            );
          })}
        </div>
      </Section>

      <WishSection
        search={search}
        fields={fields}
        evaluation={evaluation}
        onChange={onChange}
        onAdd={(field) => {
          focusNext.current = `.wishes [aria-label="Wish: ${field.label}"]`;
        }}
      />

      <OwnQuestionSection />
    </main>
  );
}

/** A limit without a value. */
function newLimit(field: Field): Limit {
  const wanted = isLessBetter(field) ? "<=" : ">=";
  const op = field.kind === "number" ? wanted : (field.operators[0] ?? "=");
  return { field: field.key, op, value: null, if_unknown: "flag" };
}
