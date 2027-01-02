import type { Score } from "./api";
import { texts } from "./texts";

/** The score as a number and a bar. The solid part is known, and the hatched part could still come. */
export function ScoreBar({ score }: { score: Score }) {
  const { points, best } = score;
  const known = points ?? 0;
  const text =
    points === null
      ? texts().home.score.none
      : texts().home.score.of100(Math.round(points), Math.round(best));
  return (
    <span className="score" title={text}>
      <span className="visually-hidden">{text}</span>
      <b aria-hidden="true">{points === null ? "–" : Math.round(points)}</b>
      <PointsBar known={known} unknown={best - known} most={100} />
    </span>
  );
}

/** A bar of `most` points: solid for known points, hatched for points that could still come. */
export const PointsBar = ({ known, unknown, most }: { known: number; unknown: number; most: number }) => (
  <span className="points-bar" aria-hidden="true">
    <i style={{ width: `${(known / most) * 100}%` }} />
    <u style={{ width: `${(unknown / most) * 100}%` }} />
  </span>
);
