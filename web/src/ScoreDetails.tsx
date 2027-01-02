import type { Field, House, Wish } from "./api";
import { PointsBar } from "./ScoreBar";
import { texts, write } from "./texts";

interface Props {
  house: House;
  fields: Map<string, Field>;
  wishes: Wish[];
}

/** Where the score of a home comes from: each group, and each wish in it. */
export function ScoreDetails({ house, fields, wishes }: Props) {
  const { score } = house;
  const words = texts().home.score;
  const others = wishes.filter((wish) => house.not_applicable.includes(wish.field));
  if (!score) return null;
  return (
    <section>
      <h3>{score.points === null ? words.noneYet : words.why(Math.round(score.points))}</h3>
      {score.best - (score.points ?? 0) >= 0.5 && <p>{words.canReach(Math.round(score.best))}</p>}
      {others.length > 0 && (
        <p>
          {words.doesNotApply(
            others
              .flatMap((wish) => {
                const field = fields.get(wish.field);
                return field ? [write(field.label)] : [];
              })
              .join("; "),
          )}
        </p>
      )}
      {house.score_groups.map((group) => (
        <div key={group.group}>
          <div className="group-score">
            <h4>{texts().home.groups[group.group]}</h4>
            <PointsBar known={group.points} unknown={group.unknown} most={group.most} />
            <span>{words.pointsOf(points(group.points), points(group.most))}</span>
          </div>
          <dl className="facts">
            {group.parts.map((part) => (
              <div key={part.field}>
                <dt>
                  {(() => {
                    const field = fields.get(part.field);
                    return field && write(field.label);
                  })()}
                </dt>
                <dd>
                  {part.points === null ? (
                    <span className="unknown">{words.notKnownUpTo(points(part.most))}</span>
                  ) : (
                    words.pointsOf(points(part.points), points(part.most))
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
