import type { Field, HomeGroup, Median, Search } from "./api";
import { ASKING_PRICES } from "./comparison";
import { formatValue } from "./format";
import { countText, groupName } from "./groups";
import { HomeCard } from "./HomeCards";
import type { Picks } from "./picks";
import { useTags } from "./tags";
import { useRowKeys } from "./useRowKeys";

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
              {field && <small>{field.label}</small>}
              <h2>{groupName(group, field, by)}</h2>
              <small>{countText(group, "matches")}</small>
            </div>
            {group.count < LEAST_FOR_MEDIAN ? (
              <p className="no-medians">
                <small>
                  {group.count === 0
                    ? "No home fits, so there are no medians."
                    : `No medians, because a median needs at least ${LEAST_FOR_MEDIAN} homes.`}
                </small>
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
                  Show all {group.count} in the table
                </button>
              )}
            </div>
          </section>
        ))}
      </div>
      <p>
        <small>
          {fields.get("price_vs_similar")?.note} {ASKING_PRICES}
        </small>
      </p>
    </>
  );
}

/** The homes come in the order of the search, and only a score says that a home is better. */
function firstHomes({ sort, wishes }: Search, fields: Map<string, Field>): string {
  if (wishes.length > 0 && ["score", "best_score"].includes(sort.field)) return "Best homes";
  const label = fields.get(sort.field)?.label ?? "Price";
  return `First homes by ${label.charAt(0).toLowerCase()}${label.slice(1)}`;
}

function MedianRow({ median, field, most }: { median: Median; field: Field | undefined; most: number }) {
  if (!field) return null;
  const { value, known, unknown, not_applicable } = median;
  const total = known + unknown;
  const others = not_applicable > 0 && total > 0 ? `, does not apply to ${not_applicable}` : "";
  return (
    <div className="median">
      <span>
        Median {field.label.charAt(0).toLowerCase()}
        {field.label.slice(1)}
      </span>
      {total === 0 ? (
        <span className="not-applicable">does not apply</span>
      ) : (
        <>
          {value === null ? (
            <span className="unknown">not shown</span>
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
              ? `known for ${known} of ${total}, and a median needs ${LEAST_FOR_MEDIAN}`
              : unknown === 0
                ? `known for all ${known}`
                : `known for ${known} of ${total}`}
            {others}
          </small>
        </>
      )}
    </div>
  );
}
