import { PenLine } from "lucide-react";
import { useMemo, useState } from "react";

import type { HomeType, Place, Region } from "../api";
import { useMapFile, useRegions } from "./api";
import { drawnBorders, useDrawingCheck, useDrawingProblem } from "./drawing";
import { DrawingPanel } from "./DrawingPanel";
import { LazyMap } from "./LazyMap";
import { MapFileBar } from "./MapFileBar";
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
      {place.score && place.score.points !== null && <small> score {Math.round(place.score.points)}</small>}
      {here.includes(place) && <PickBox home={place} picks={picks} />}
    </li>
  );
  return (
    <section className="map" aria-label="Map">
      {isReady && (
        <LazyMap
          label="Map of the homes"
          places={placed}
          regions={shownRegions}
          chosen={chosen}
          pointed={pointed}
          build={file.state?.installed?.build ?? null}
          memory={`${search} ${only ? only.join() : JSON.stringify(regions)}`}
          {...(only && { fits: "homes" })}
          credits={[ADDRESS_CREDIT, ...(borders ? [borders.credit] : [])]}
          onChoose={(home) => {
            setSameSpot([]);
            onChoose(home);
          }}
          onSameSpot={setSameSpot}
          onDrawn={drawing && canDraw && check.isIdle ? check.mutate : undefined}
        />
      )}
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
          <PenLine /> Draw a region
        </button>
      )}
      {!drawing && here.length === 0 && current && (
        <div className="map-note at-top row" role="group" aria-label="Chosen home">
          <b>{current.street}</b>
          <StarButton home={current} tags={tags} />
          <PickButton home={current} picks={picks} />
        </div>
      )}
      {!drawing && here.length > 0 && (
        <div className="map-note at-top" role="group" aria-label="Homes on the same spot">
          <div className="row spread">
            <b>{here.length} homes on the same spot</b>
            <button
              onClick={() => {
                setSameSpot([]);
              }}
            >
              Close
            </button>
          </div>
          <ul>{here.map((place) => link(place, onChoose))}</ul>
        </div>
      )}
      {!drawing && (
        <div className="map-note map-corner">
          <MapFileBar file={file} />
          <small>
            {places?.some((place) => place.score) &&
              "The number in a circle is the score. A dashed edge means that much is unknown. "}
            A square counts homes that stand close together.
          </small>
          {elsewhere.length > 0 && (
            <details>
              <summary>
                {elsewhere.length} {elsewhere.length === 1 ? "home is" : "homes are"} not on the map
              </summary>
              <p>We do not know where {elsewhere.length === 1 ? "it is" : "they are"}.</p>
              <ul>{elsewhere.map((place) => link(place, onOpen))}</ul>
            </details>
          )}
          {missing.length > 0 && (
            <p role="status">
              No border to show for {missing.map((code) => municipalities[code] ?? code).join(", ")}.
            </p>
          )}
          {error && <p role="alert">{error.message}</p>}
        </div>
      )}
    </section>
  );
}
