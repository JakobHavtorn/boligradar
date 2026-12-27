import { useMutation, useQuery } from "@tanstack/react-query";

import { send, type HomeType } from "../api";
import type { Point, RegionBorders } from "./api";

/** What a drawing would mean as a region. Nothing is stored or collected yet. */
export interface CheckedDrawing {
  /** The shape, without small loops where the line crossed itself. */
  drawing: Point[];
  /** All postcodes that the drawing touches. */
  postcodes: string[];
  /** The postcodes that we have to collect first. */
  new_postcodes: string[];
  /** Collected homes inside the drawing. */
  homes: number;
  /** Collected homes in its postcodes whose place we do not know. */
  unplaced: number;
}

/** Why the user cannot draw now, or `null`. */
export const useDrawingProblem = (isAsked: boolean) =>
  useQuery({
    queryKey: ["drawings"],
    queryFn: () => send<{ problem: string | null }>("/api/drawings"),
    enabled: isAsked,
    // The user can add the key while the page is open.
    staleTime: 0,
  });

/** Only homes of these types count. */
export const useDrawingCheck = (homeTypes: HomeType[]) =>
  useMutation({
    mutationFn: (points: Point[]) =>
      send<CheckedDrawing>("/api/drawings", "POST", { points, home_types: homeTypes }),
  });

/** The drawing as something that the map can show. */
export const drawnBorders = (points: Point[]): RegionBorders => ({
  name: "",
  borders: [[[...points, ...points.slice(0, 1)]]],
  missing: [],
});

/** A line without the corners that lie closer than `tolerance` to it (Ramer, Douglas and Peucker). */
export function simplify(line: Point[], tolerance: number): Point[] {
  const first = line[0];
  const last = line.at(-1);
  if (!first || !last || line.length < 3) return line;
  let farthest = 0;
  let distance = 0;
  line.forEach((point, index) => {
    const away = distanceTo(point, first, last);
    if (away > distance) [farthest, distance] = [index, away];
  });
  if (distance <= tolerance) return [first, last];
  return [
    ...simplify(line.slice(0, farthest + 1), tolerance).slice(0, -1),
    ...simplify(line.slice(farthest), tolerance),
  ];
}

function distanceTo([x, y]: Point, [x1, y1]: Point, [x2, y2]: Point): number {
  const [dx, dy] = [x2 - x1, y2 - y1];
  const length = dx * dx + dy * dy;
  const along = length === 0 ? 0 : Math.max(0, Math.min(1, ((x - x1) * dx + (y - y1) * dy) / length));
  return Math.hypot(x - x1 - along * dx, y - y1 - along * dy);
}
