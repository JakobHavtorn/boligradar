import type { Field, HomeGroup, Median, Search } from "./api";
import { askingPrices } from "./comparison";
import { formatValue } from "./format";
import { countText, groupName } from "./groups";
import { HomeCard } from "./HomeCards";
import type { Picks } from "./picks";
import { texts } from "./texts";
import { useTags } from "./tags";
import { useRowKeys } from "./useRowKeys";
import { write } from "./texts";

/** A median of fewer homes says more about one home than about the group. The API has the same number. */
const LEAST_FOR_MEDIAN = 3;

interface Props {
  search: Search;
  groups: HomeGroup[];
  /** The field that makes the groups. Without one, they are regions, or the tags of the user. */
  field: Field | undefined;
  /** What the groups are made by, such as `region` or `tag`. */
  by: string;
  fields: Map<string, Field>;
  startAt: number | null;
  picks: Picks;
  onOpen: (home: number) => void;
  onShowAll: (group: string) => void;
}

/** Groups of homes beside each other, with their medians and first homes. */
export function GroupColumns({
  search,
  groups,
  field,
  by,
  fields,
  startAt,
  picks,
  onOpen,
  onShowAll,
}: Props) {
  const ids = groups.flatMap((group) => group.rows.map((row) => row.id));
  const starts = groups.map((_, at) => groups.slice(0, at).reduce((sum, one) => sum + one.rows.length, 0));
  const tags = useTags();
  const said = texts().list.grouping;
  const { list, itemProps } = useRowKeys<HTMLDivElement>({
    ids,
    startAt,
    onOpen,
    actions: { x: picks.toggle, f: tags.toggleFavourite },
  });
  // One scale for each number, so that its bars can be compared between the groups.
  const most = (key: string) =>
    Math.max(...groups.map((group) => group.medians.find((one) => one.field === key)?.value ?? 0));
  return (
    <>
      <div className="groups" ref={list}>
        {groups.map((group, at) => (
          <section key={group.key} className="group">
            <div className="group-head">
              {field && <small>{write(field.label)}</small>}
              <h2>{groupName(group, field, by)}</h2>
              <small>{countText(group, "matches")}</small>
            </div>
            {group.count < LEAST_FOR_MEDIAN ? (
              <p className="no-medians">
                <small>{group.count === 0 ? said.noMedianNone : said.noMedian(LEAST_FOR_MEDIAN)}</small>
              </p>
            ) : (
              group.medians.map((median) => (
                <MedianRow
                  key={median.field}
                  median={median}
                  field={fields.get(median.field)}
                  most={most(median.field)}
                />
              ))
            )}
            <div className="group-homes">
              {group.count > 0 && <h3>{firstHomes(search, fields)}</h3>}
              <ul className="cards">
                {group.rows.map((row, index) => (
                  <HomeCard
                    key={row.id}
                    row={row}
                    fields={fields}
                    picks={picks}
                    tags={tags}
                    showsComparison
                    itemProps={itemProps(row.id, (starts[at] ?? 0) + index)}
                  />
                ))}
              </ul>
              {group.count > 0 && (
                <button
                  className="link"
                  onClick={() => {
                    onShowAll(group.key);
                  }}
                >
                  {said.allInTable(group.count)}
                </button>
              )}
            </div>
          </section>
        ))}
      </div>
      <p>
        <small>
          {(() => {
            const note = fields.get("price_vs_similar")?.note;
            return note && write(note);
          })()}{" "}
          {askingPrices()}
        </small>
      </p>
    </>
  );
}

/** The homes come in the order of the search, and only a score says that a home is better. */
function firstHomes({ sort, wishes }: Search, fields: Map<string, Field>): string {
  const said = texts().list.grouping;
  if (wishes.length > 0 && ["score", "best_score"].includes(sort.field)) return said.bestHomes;
  const field = fields.get(sort.field);
  const label = field ? write(field.label) : "Price";
  return said.firstHomes(`${label.charAt(0).toLowerCase()}${label.slice(1)}`);
}

function MedianRow({ median, field, most }: { median: Median; field: Field | undefined; most: number }) {
  if (!field) return null;
  const { value, known, unknown, not_applicable } = median;
  const said = texts();
  const total = known + unknown;
  const others = not_applicable > 0 && total > 0 ? said.list.grouping.notApplicable(not_applicable) : "";
  return (
    <div className="median">
      <span>
        {said.list.grouping.median(
          `${write(field.label).charAt(0).toLowerCase()}${write(field.label).slice(1)}`,
        )}
      </span>
      {total === 0 ? (
        <span className="not-applicable">{said.common.doesNotApply}</span>
      ) : (
        <>
          {value === null ? (
            <span className="unknown">{said.list.grouping.notShown}</span>
          ) : (
            <b>
              <span className={field.is_estimate ? "estimate" : undefined}>
                {formatValue(field, Math.round(value))}
              </span>
            </b>
          )}
          <span className={value === null ? "median-bar hatched" : "median-bar"} aria-hidden="true">
            {value !== null && <i style={{ width: `${most > 0 ? (value / most) * 100 : 0}%` }} />}
          </span>
          <small>
            {value === null
              ? said.list.grouping.knownForNeeds(known, total, LEAST_FOR_MEDIAN)
              : unknown === 0
                ? said.list.grouping.knownForAll(known)
                : said.list.grouping.knownFor(known, total)}
            {others}
          </small>
        </>
      )}
    </div>
  );
}
