import { layers, namedFlavor } from "@protomaps/basemaps";
import type { LayerSpecification, StyleSpecification } from "maplibre-gl";

import type { Colours, Theme } from "./theme";

/** The font of the page. The map draws its letters on this computer, so no font server is needed. */
export const FONT = "Overpass Variable";

const FINEST_TILES = 15;
// They need a file with symbols. Shops and road numbers are not what the user looks for here.
const LEFT_OUT = new Set(["pois", "roads_shields", "roads_oneway"]);

/**
 * How the background looks: quiet, so that the homes stand out.
 * Without a map file, there is only the colour of the sea.
 */
export function backgroundStyle(build: string | null, theme: Theme, colours: Colours): StyleSpecification {
  const sea: LayerSpecification = {
    id: "sea",
    type: "background",
    paint: { "background-color": colours.sea },
  };
  if (build === null) return { version: 8, sources: {}, layers: [sea] };
  const flavor = {
    ...namedFlavor(theme),
    background: colours.sea,
    water: colours.sea,
    regular: FONT,
    bold: FONT,
    italic: FONT,
  };
  return {
    version: 8,
    sources: {
      background: {
        type: "vector",
        tiles: [`${window.location.origin}/api/map/tiles/${build}/{z}/{x}/{y}`],
        maxzoom: FINEST_TILES,
        attribution:
          '<a href="https://protomaps.com">Protomaps</a> © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      },
    },
    layers: layers("background", flavor, { lang: "da" })
      .filter((layer) => !LEFT_OUT.has(layer.id))
      .map(withoutSymbol),
  };
}

function withoutSymbol(layer: LayerSpecification): LayerSpecification {
  if (layer.type !== "symbol" || !layer.layout) return layer;
  const layout = { ...layer.layout };
  delete layout["icon-image"];
  return { ...layer, layout };
}
