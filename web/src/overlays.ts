import { useQuery } from "@tanstack/react-query";

import { send } from "./api";
import type { OverlayView } from "./server";

/** What the map can show on top of the homes. The order is the one of the server. */
export type OverlayId = "noise" | "soil" | "flooding" | "nature" | "aerial";

export const OVERLAY_IDS: OverlayId[] = ["noise", "soil", "flooding", "nature", "aerial"];

/** One overlay as the server describes it: its tiles, its source and its legend. */
export type Overlay = OverlayView & { id: OverlayId };

/** The shapes of some tiles, as GeoJSON in longitude and latitude. */
export type Shapes = {
  type: "FeatureCollection";
  features: {
    type: "Feature";
    properties: Record<string, unknown>;
    geometry: { type: string; coordinates: unknown };
  }[];
};

/** What the map shows at one moment: the part of it that the user sees, and how near it is. */
export interface View {
  zoom: number;
  west: number;
  south: number;
  east: number;
  north: number;
}

const ALL_IDS = new Set<string>(OVERLAY_IDS);
const HOUR = 3_600_000;

/** The overlays that the map can switch on. The aerial photos appear only while their token works. */
export const useOverlays = () =>
  useQuery({
    queryKey: ["overlays"],
    queryFn: async () => {
      const all = await send<OverlayView[]>("/api/overlays");
      // The page leaves out what it does not know, so that a newer server changes nothing here.
      return all.filter((one): one is Overlay => ALL_IDS.has(one.id));
    },
    staleTime: HOUR,
  });

/** Where the tiles of a picture overlay come from: from this server, which keeps its own copy. */
export const tileUrl = (id: OverlayId) => `${window.location.origin}/api/overlays/${id}/tiles/{z}/{x}/{y}`;

/** The tile of one zoom that a latitude is in. The first row is at the top of the map. */
export function rowOf(latitude: number, size: number): number {
  const angle = (latitude * Math.PI) / 180;
  return Math.floor(((1 - Math.log(Math.tan(Math.PI / 4 + angle / 2)) / Math.PI) / 2) * size);
}

/** The tiles of the zoom of an overlay that the view shows, with one neighbour on each side. */
export function shapeTiles(overlay: Overlay, view: View): [number, number, number][] {
  const size = 2 ** overlay.zoom;
  const west = Math.floor(((view.west + 180) / 360) * size);
  const east = Math.floor(((view.east + 180) / 360) * size);
  const tiles: [number, number, number][] = [];
  for (let x = west; x <= east; x++) {
    for (
      let y = Math.max(0, rowOf(view.north, size) - 1);
      y <= Math.min(size - 1, rowOf(view.south, size) + 1);
      y++
    ) {
      tiles.push([overlay.zoom, x, y]);
    }
  }
  return tiles;
}

/** The shapes of the tiles of one overlay, asked together and joined for the map.

 * The same shape can lie in two tiles, so the map draws it twice, which the eye cannot see.
 */
export async function shapesOf(overlay: Overlay, tiles: [number, number, number][]): Promise<Shapes> {
  const answers = await Promise.all(
    tiles.map(([zoom, x, y]) => send<Shapes>(`/api/overlays/${overlay.id}/shapes/${zoom}/${x}/${y}`)),
  );
  return { type: "FeatureCollection", features: answers.flatMap((one) => one.features) };
}

/** Asks for one tile of a picture overlay. The answer says why it cannot load, or that it can. */
export async function askTile(id: OverlayId, tile: [number, number, number]): Promise<string | null> {
  const [zoom, x, y] = tile;
  const answer = await fetch(`/api/overlays/${id}/tiles/${zoom}/${x}/${y}`);
  if (answer.ok || answer.status === 204) return null; // 204: nothing is mapped on this tile.
  if (answer.status === 503) {
    const problem = (await answer.json()) as { detail?: string };
    return problem.detail ?? "The service did not answer.";
  }
  return `The server answered ${answer.status}.`;
}

/** The tile of the middle of the view, which stands for the tiles that the user sees. */
export function centreTile(view: View): [number, number, number] {
  const zoom = Math.floor(view.zoom);
  const size = 2 ** zoom;
  const x = Math.floor((((view.west + view.east) / 2 + 180) / 360) * size);
  return [zoom, x, rowOf((view.south + view.north) / 2, size)];
}
