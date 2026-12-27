import { useState } from "react";

import type { Place, Region } from "../api";
import { useMapFile, useRegions } from "./api";
import { LazyMap } from "./LazyMap";
import { MapFileBar } from "./MapFileBar";
import { isPlaced } from "./pins";

const ADDRESS_CREDIT = "Adressedata: Klimadatastyrelsen, CC BY 4.0";

interface Props {
  search: number;
  regions: Region[];
  municipalities: Record<string, string>;
  /** The homes to show, or `undefined` until they are known. */
  places: Place[] | undefined;
  chosen: number | null;
  /** The home under the mouse in the list. */
  pointed: number | null;
  onChoose: (home: number) => void;
  onOpen: (home: number) => void;
}

/** The map of a search, with what the map itself cannot show. */
export function MapPanel(props: Props) {
  const { search, regions, municipalities, places, chosen, pointed, onChoose, onOpen } = props;
  const file = useMapFile();
  const { data: borders, error } = useRegions(search, regions);
  const [sameSpot, setSameSpot] = useState<number[]>([]);
  // The map starts where the regions are, so it waits for them.
  const hasBorders = borders !== undefined || error !== null;
  const isReady = places !== undefined && file.state !== undefined && hasBorders;
  const elsewhere = places?.filter((place) => !isPlaced(place)) ?? [];
  const missing = borders?.regions.flatMap((region) => region.missing) ?? [];
  const here = places?.filter((place) => sameSpot.includes(place.id)) ?? [];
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
    </li>
  );
  return (
    <section className="map" aria-label="Map">
      {isReady && (
        <LazyMap
          label="Map of the homes"
          places={places.filter(isPlaced)}
          regions={borders?.regions ?? []}
          chosen={chosen}
          pointed={pointed}
          build={file.state?.installed?.build ?? null}
          memory={`${search} ${JSON.stringify(regions)}`}
          credits={[ADDRESS_CREDIT, ...(borders ? [borders.credit] : [])]}
          onChoose={(home) => {
            setSameSpot([]);
            onChoose(home);
          }}
          onSameSpot={setSameSpot}
        />
      )}
      {here.length > 0 && (
        <div className="map-note same-spot" role="group" aria-label="Homes on the same spot">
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
    </section>
  );
}
