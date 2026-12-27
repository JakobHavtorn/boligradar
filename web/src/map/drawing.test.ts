import { expect, it } from "vitest";

import type { Point } from "./api";
import { simplify } from "./drawing";

it("keeps the corners of a line, and drops the points between them", () => {
  const side = (from: Point, to: Point): Point[] =>
    Array.from({ length: 50 }, (_, step) => [
      from[0] + ((to[0] - from[0]) * step) / 49,
      // A hand is never quite steady.
      from[1] + ((to[1] - from[1]) * step) / 49 + (step % 2),
    ]);
  const line = [...side([0, 0], [100, 0]), ...side([100, 0], [100, 80]), ...side([100, 80], [0, 0])];
  const corners = simplify(line, 2);
  expect(corners.length).toBeLessThan(8);
  expect(corners[0]).toEqual([0, 0]);
  expect(corners.some(([x, y]) => Math.hypot(x - 100, y - 80) < 3)).toBe(true);
});
