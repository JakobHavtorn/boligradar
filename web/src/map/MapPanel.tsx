import { PenLine } from "lucide-react";
import { useMemo, useState } from "react";

import type { HomeType, Place, Region } from "../api";
import { useOverlays, type View } from "../overlays";
import { texts } from "../texts";
import { useMapFile, useRegions } from "./api";
import { drawnBorders, useDrawingCheck, useDrawingProblem } from "./drawing";
import { DrawingPanel } from "./DrawingPanel";
import { LazyMap } from "./LazyMap";
import { MapFileBar } from "./MapFileBar";
import { OverlayPanel, readChoice, useOverlayState, writeChoice } from "./OverlayPanel";
import { byAddress, isPlaced } from "./pins";
import { PickBox, PickButton } from "../PickControls";
import { StarButton } from "../TagControls";
import { useTags } from "../tags";
import type { Picks } from "../picks";
import { freeName, isNameFree } from "../names";

const ADDRESS_CREDIT = "Adressedata: Klimadatastyrelsen, CC BY 4.0";

interface Props {
  search: number;
  regions: Region[];
  homeTypes: HomeType[];
  municipalities: Record<string, string>;
  /** The homes to show, or `undefined` until they are known. */
  places: Place[] | undefined;
  /** When the places are a choice of the homes, their ids. The map then starts at them. */
  only: number[] | undefined;
  chosen: number | null;
  /** The home under the mouse in the list. */
  pointed: number | null;
  picks: Picks;
  onChoose: (home: number) => void;
  onOpen: (home: number) => void;
  /** What the user draws: a new region, or the shape of the region at this place. `null` when they do not. */
  drawing: { at: number | null } | null;
  onDraw: () => void;
  /** The drawing has ended, with a region or without one. */
  onDrawn: (region: Region | null) => void;
}

/** The map of a search, with what the map itself cannot show. */
export function MapPanel(props: Props) {
  const {
    search,
    regions,
    homeTypes,
    municipalities,
    places,
    only,
    chosen,
    pointed,
    picks,
    onChoose,
    onOpen,
  } = props;
  const { drawing, onDraw, onDrawn } = props;
  const drawingProblem = useDrawingProblem(drawing !== null);
  const check = useDrawingCheck(homeTypes);
  const canDraw = drawingProblem.data?.problem === null;
  const endDrawing = (region: Region | null) => {
    check.reset();
    onDrawn(region);
  };
  const file = useMapFile();
  const { data: borders, error } = useRegions(regions);
  // The overlays of the map: which the user switched on, what they show, and what they say.
  const overlays = useOverlays();
  const offered = useMemo(() => overlays.data ?? [], [overlays.data]);
  const [choice, setChoice] = useState(readChoice);
  const [view, setView] = useState<View | null>(null);
  const on = choice.filter((id) => offered.some((one) => one.id === id));
  const overlayState = useOverlayState(offered, on, view);
  const colours = useMemo(
    () =>
      Object.fromEntries(
        offered.map((one) => [one.id, Object.fromEntries(one.legend.map((mark) => [mark.key, mark.colour]))]),
      ),
    [offered],
  );
  const [caseOf, setCaseOf] = useState<Record<string, unknown> | null>(null);
  const [sameSpot, setSameSpot] = useState<number[]>([]);
  // The map starts where the regions are, so it waits for them.
  const hasBorders = borders !== undefined || error !== null;
  const isReady = places !== undefined && file.state !== undefined && hasBorders;
  const elsewhere = places?.filter((place) => !isPlaced(place)) ?? [];
  const tags = useTags();
  // Only a new list or a new star draws the pins again.
  const starKey = (places ?? []).flatMap((place) => (tags.isFavourite(place.id) ? [place.id] : [])).join();
  const placed = useMemo(() => {
    const starred = new Set(starKey.split(",").map(Number));
    return (places ?? []).filter(isPlaced).map((place) => ({ ...place, isFavourite: starred.has(place.id) }));
  }, [places, starKey]);
  const shownRegions = (borders?.regions ?? []).filter((_, index) => index !== drawing?.at);
  const shape = check.data?.drawing ?? check.variables;
  if (drawing && shape) shownRegions.push(drawnBorders(shape));
  const redrawn = drawing?.at == null ? undefined : regions[drawing.at];
  const missing = borders?.regions.flatMap((region) => region.missing) ?? [];
  const here = (places?.filter((place) => sameSpot.includes(place.id)) ?? []).sort(byAddress);
  const current = places?.find((place) => place.id === chosen);
  const link = (place: Place, onClick: (id: number) => void) => (
    <li key={place.id}>
      <button
        className="link"
        onClick={() => {
          onClick(place.id);
        }}
      >
        {place.street}, {place.city}
      </button>
      {place.score && place.score.points !== null && (
        <small> {texts().map.score(Math.round(place.score.points))}</small>
      )}
      {here.includes(place) && <PickBox home={place} picks={picks} />}
    </li>
  );
  const said = texts().map;
  return (
    <section className="map" aria-label={said.name}>
      {isReady && (
        <LazyMap
          label={said.ofHomes}
          places={placed}
          regions={shownRegions}
          chosen={chosen}
          pointed={pointed}
          build={file.state?.installed?.build ?? null}
          memory={`${search} ${only ? only.join() : JSON.stringify(regions)}`}
          {...(only && { fits: "homes" })}
          credits={[ADDRESS_CREDIT, ...(borders ? [borders.credit] : [])]}
          overlays={{
            on,
            shapes: overlayState.shapes,
            colours,
            onView: setView,
            onShape: (id, properties) => {
              if (id === "soil") setCaseOf(properties);
            },
          }}
          onChoose={(home) => {
            setSameSpot([]);
            onChoose(home);
          }}
          onSameSpot={setSameSpot}
          onDrawn={drawing && canDraw && check.isIdle ? check.mutate : undefined}
        />
      )}
      <OverlayPanel
        overlays={offered}
        on={on}
        onChoice={(ids) => {
          setChoice(ids);
          writeChoice(ids);
        }}
        state={overlayState}
        view={view}
      />
      {drawing ? (
        <DrawingPanel
          problem={
            drawingProblem.data?.problem ?? drawingProblem.error?.message ?? check.error?.message ?? null
          }
          isChecking={check.isPending}
          checked={check.data}
          name={redrawn?.name ?? freeName(regions)}
          isNameFree={(name) => isNameFree(regions, name, drawing.at)}
          onAgain={canDraw ? check.reset : undefined}
          onSave={endDrawing}
          onCancel={() => {
            endDrawing(null);
          }}
        />
      ) : (
        <button className="draw-button" onClick={onDraw}>
          <PenLine /> {said.drawRegion}
        </button>
      )}
      {!drawing && caseOf && <SoilCaseNote properties={caseOf} onClose={() => setCaseOf(null)} />}
      {!drawing && here.length === 0 && current && (
        <div className="map-note at-top row" role="group" aria-label={said.chosenHome}>
          <b>{current.street}</b>
          <StarButton home={current} tags={tags} />
          <PickButton home={current} picks={picks} />
        </div>
      )}
      {!drawing && here.length > 0 && (
        <div className="map-note at-top" role="group" aria-label={said.sameSpot}>
          <div className="row spread">
            <b>{said.sameSpotCount(here.length)}</b>
            <button
              onClick={() => {
                setSameSpot([]);
              }}
            >
              {said.close}
            </button>
          </div>
          <ul>{here.map((place) => link(place, onChoose))}</ul>
        </div>
      )}
      {!drawing && (
        <div className="map-note map-corner">
          <MapFileBar file={file} />
          <small>
            {places?.some((place) => place.score) && said.scoreNote}
            {said.squaresNote}
            {places?.some((place) => place.perhaps_gone) && said.perhapsNote}
          </small>
          {places?.some((place) => place.score) && <ScoreKey />}
          {elsewhere.length > 0 && (
            <details>
              <summary>{said.notOnMap(elsewhere.length)}</summary>
              <p>{said.where(elsewhere.length)}</p>
              <ul>{elsewhere.map((place) => link(place, onOpen))}</ul>
            </details>
          )}
          {missing.length > 0 && (
            <p role="status">
              {said.noBorder(missing.map((code) => municipalities[code] ?? code).join(", "))}
            </p>
          )}
          {error && <p role="alert">{error.message}</p>}
        </div>
      )}
    </section>
  );
}

/** What the map says when the user presses a registered area of contaminated land. */
function SoilCaseNote({ properties, onClose }: { properties: Record<string, unknown>; onClose: () => void }) {
  const t = texts().overlays;
  const mark = t.marks[String(properties.status) as keyof typeof t.marks];
  return (
    <div className="map-note at-top" role="group" aria-label={t.caseTitle}>
      <b>{t.case(String(properties.number), String(properties.name ?? ""))}</b>
      <small>{mark ?? String(properties.status)}</small>
      {typeof properties.report_url === "string" && (
        <a href={properties.report_url} target="_blank" rel="noreferrer">
          {t.openReport}
        </a>
      )}
      <button onClick={onClose}>{texts().tags.close}</button>
    </div>
  );
}

/** Explains the marks of the homes on the map: solid is known, hatched is unknown, dashed is an estimate. */
const ScoreKey = () => {
  const said = texts().map.scoreKey;
  return (
    <span className="key">
      <span>
        <i className="solid" /> {said.known}
      </span>
      <span>
        <i className="hatched" /> {said.unknown}
      </span>
      <span className="estimate">{said.estimate}</span>
    </span>
  );
};
