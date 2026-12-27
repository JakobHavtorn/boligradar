import type { Field, House, Wish } from "./api";
import { PointsBar } from "./ScoreBar";
import { GROUP_NAMES } from "./wishes";

interface Props {
  house: House;
  fields: Map<string, Field>;
  wishes: Wish[];
}

/** Where the score of a home comes from: each group, and each wish in it. */
export function ScoreDetails({ house, fields, wishes }: Props) {
  const { score } = house;
  const others = wishes.filter((wish) => house.not_applicable.includes(wish.field));
  if (!score) return null;
  return (
    <section>
      <h2>{score.points === null ? "No score yet" : `Why it scores ${Math.round(score.points)}`}</h2>
      {score.best - (score.points ?? 0) >= 0.5 && (
        <p>It can reach {Math.round(score.best)} when the unknown wishes hold.</p>
      )}
      {others.length > 0 && (
        <p>
          Does not apply to this home: {others.map((wish) => fields.get(wish.field)?.label).join("; ")}. The
          other wishes share those points.
        </p>
      )}
      {house.score_groups.map((group) => (
        <div key={group.group}>
          <div className="group-score">
            <h3>{GROUP_NAMES[group.group]}</h3>
            <PointsBar known={group.points} unknown={group.unknown} most={group.most} />
            <span>
              {points(group.points)} of {points(group.most)}
            </span>
          </div>
          <dl className="facts">
            {group.parts.map((part) => (
              <div key={part.field}>
                <dt>{fields.get(part.field)?.label}</dt>
                <dd>
                  {part.points === null ? (
                    <span className="unknown">not known, up to {points(part.most)}</span>
                  ) : (
                    `${points(part.points)} of ${points(part.most)}`
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </section>
  );
}

const format = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 1 });
const points = (value: number) => format.format(value);
