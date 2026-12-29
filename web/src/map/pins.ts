import type { Place, RouteLine } from "../api";
import type { Point, RegionBorders } from "./api";
import { FONT } from "./style";
import type { Colours } from "./theme";

/** From this many points that could still come, the pin has a dashed edge. */
const MUCH_UNKNOWN = 35;

export type Placed = Place & { point: Point };

/** A place with a name that is not a home. */
export interface Spot {
  id: string;
  name: string;
  point: Point;
}

export const isPlaced = (place: Place): place is Placed => place.point !== null;

const order = new Intl.Collator("da", { numeric: true });
const addressOf = ({ street }: Place) => street.replace(/, *st\b/i, ", 0").replace(/, *kld?\b/i, ", ");

/** Puts the apartments of a building in the order of floor and door, from the bottom. */
export const byAddress = (one: Place, other: Place) => order.compare(addressOf(one), addressOf(other));

/**
 * The name of the picture for a home. Homes with the same look share it.
 * A home without a score is a dot when the search has no wishes, and a "?" when no wish is known.
 */
export function pinOf({ score }: Pick<Place, "score">): string {
  if (!score) return "pin dot";
  const points = score.points === null ? "?" : Math.round(score.points);
  return `pin ${points}${score.best - (score.points ?? 0) > MUCH_UNKNOWN ? " dashed" : ""}`;
}

export const homeFeatures = (places: Placed[]) => ({
  type: "FeatureCollection" as const,
  features: places.map((place) => ({
    type: "Feature" as const,
    properties: { id: place.id, pin: pinOf(place) },
    geometry: { type: "Point" as const, coordinates: place.point },
  })),
});

export const regionFeatures = (regions: RegionBorders[]) => ({
  type: "FeatureCollection" as const,
  features: regions.map(({ name, borders }) => ({
    type: "Feature" as const,
    properties: { name },
    geometry: { type: "MultiPolygon" as const, coordinates: borders },
  })),
});

export const spotFeatures = (spots: Spot[]) => ({
  type: "FeatureCollection" as const,
  features: spots.map(({ id, name, point }) => ({
    type: "Feature" as const,
    properties: { id, name },
    geometry: { type: "Point" as const, coordinates: point },
  })),
});

export const routeFeatures = (routes: RouteLine[]) => ({
  type: "FeatureCollection" as const,
  features: routes.map(({ mode, points }) => ({
    type: "Feature" as const,
    properties: { mode },
    geometry: { type: "LineString" as const, coordinates: points },
  })),
});

export type Bounds = [west: number, south: number, east: number, north: number];

const DENMARK: Bounds = [8, 54.5, 12.8, 57.8];

/** The part of the map to start with: the regions, or else the homes and the other places, or else the country. */
export function startBounds(regions: RegionBorders[], places: { point: Point }[]): Bounds {
  const borders = regions.flatMap((region) => region.borders.flat(2));
  const points = borders.length > 0 ? borders : places.map((place) => place.point);
  return boundsOf(points) ?? DENMARK;
}

/** The box around some points. */
export function boundsOf(points: Point[]): Bounds | null {
  if (points.length === 0) return null;
  // With a loop, because a border can have more points than a function takes arguments.
  const bounds: Bounds = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [longitude, latitude] of points) {
    bounds[0] = Math.min(bounds[0], longitude);
    bounds[1] = Math.min(bounds[1], latitude);
    bounds[2] = Math.max(bounds[2], longitude);
    bounds[3] = Math.max(bounds[3], latitude);
  }
  return bounds;
}

/** Draws the picture with a name from `pinOf`, or `group <count>` for homes that stand close together. */
export function drawPin(name: string, colours: Colours, scale: number): ImageData {
  const [kind, text = "", dashed] = name.split(" ");
  if (kind === "group") return drawGroup(text, colours, scale);
  const size = text === "dot" ? 18 : 32;
  const pen = canvas(size, size, scale);
  const score = Number(text);
  const strength = text === "dot" ? 1 : Number.isNaN(score) ? 0 : 0.12 + 0.88 * (score / 100);
  pen.beginPath();
  pen.arc(size / 2, size / 2, size / 2 - 2, 0, 2 * Math.PI);
  pen.fillStyle = colours.land;
  pen.fill();
  pen.globalAlpha = strength;
  pen.fillStyle = colours.deep;
  pen.fill();
  pen.globalAlpha = 1;
  pen.lineWidth = dashed ? 2 : 1;
  pen.strokeStyle = text === "dot" ? colours.land : colours.deep;
  if (dashed) {
    // A light line below it, so that the gaps show on a dark pin.
    pen.stroke();
    pen.strokeStyle = colours.land;
    pen.setLineDash([3, 4]);
  }
  pen.stroke();
  if (text !== "dot") write(pen, text, size / 2, size / 2, strength > 0.5 ? colours.land : colours.ink);
  return pen.getImageData(0, 0, size * scale, size * scale);
}

/** A square, so that a count never looks like a score. */
function drawGroup(text: string, colours: Colours, scale: number): ImageData {
  const width = 18 + text.length * 8;
  const height = 26;
  const pen = canvas(width, height, scale);
  pen.beginPath();
  pen.roundRect(1, 1, width - 2, height - 2, 5);
  pen.fillStyle = colours.ink;
  pen.fill();
  pen.lineWidth = 1.5;
  pen.strokeStyle = colours.land;
  pen.stroke();
  write(pen, text, width / 2, height / 2, colours.land);
  return pen.getImageData(0, 0, width * scale, height * scale);
}

function write(pen: CanvasRenderingContext2D, text: string, x: number, y: number, colour: string) {
  pen.font = `800 13px "${FONT}", sans-serif`;
  pen.textAlign = "center";
  pen.textBaseline = "middle";
  pen.fillStyle = colour;
  pen.fillText(text, x, y + 1);
}

function canvas(width: number, height: number, scale: number): CanvasRenderingContext2D {
  const element = document.createElement("canvas");
  element.width = width * scale;
  element.height = height * scale;
  const pen = element.getContext("2d");
  if (!pen) throw new Error("This browser cannot draw the pins.");
  pen.scale(scale, scale);
  return pen;
}
