import type { Evaluation, Field, GroupBy, Search } from "./api";
import { useGroups } from "./api";
import { GroupChoice } from "./GroupChoice";
import { countText, groupName } from "./groups";
import { HomeTable, type TableGroup } from "./HomeTable";
import type { Picks } from "./picks";
import type { ListPlace } from "./place";
import { texts } from "./texts";
import { useDebounced } from "./useDebounced";
import { write } from "./texts";

/** How many homes a group shows while other groups are in the table too. */
const FIRST = 10;

interface Props {
  id: number;
  search: Search;
  evaluation: Evaluation | undefined;
  fields: Map<string, Field>;
  place: ListPlace;
  groupBy: GroupBy | null;
  /** The one group to show, with all its homes. */
  only: string | null;
  picks: Picks;
  onGroupBy: (groupBy: GroupBy | null, only: string | null) => void;
  onSort: (sort: Search["sort"]) => void;
  onOpen: (home: number) => void;
  onMore: () => void;
}

/** The homes in a table, in one list or in groups. A home that is in two regions is in both groups. */
export function TableView(props: Props) {
  const { id, search, evaluation, fields, place, groupBy, only, picks, onGroupBy, onMore } = props;
  const said = texts().list.grouping;
  const rows = only === null ? FIRST : place.rows;
  const asked = groupBy && { ...groupBy, rows, only, show: place.show };
  const { data, error } = useGroups(id, useDebounced(search, 60), asked);
  const field = groupBy ? fields.get(groupBy.by) : undefined;
  const shown = data?.groups.filter((group) => only === null || group.key === only);
  const grouped = shown?.map((group): TableGroup => {
    const canShowMore = group.rows.length < group.count;
    return {
      key: group.key,
      name: `${field ? `${write(field.label)}: ` : ""}${groupName(group, field, groupBy?.by)}`,
      text: countText(group, place.show),
      rows: group.rows,
      more: canShowMore && (
        <button
          className="link"
          onClick={() => {
            if (only === null) onGroupBy(groupBy, group.key);
            else onMore();
          }}
        >
          {only === null ? said.all(group.count) : said.more}
        </button>
      ),
    };
  });
  const groups = groupBy ? grouped : evaluation && [{ key: "all", rows: evaluation.rows }];
  return (
    <>
      <GroupChoice
        label={said.by}
        search={search}
        fields={fields}
        groupBy={groupBy}
        borders={data?.borders ?? []}
        canBeNone
        onChange={(chosen) => {
          onGroupBy(chosen, null);
        }}
      />
      {groupBy && only !== null && (
        <div className="row">
          <button
            onClick={() => {
              onGroupBy(groupBy, null);
            }}
          >
            {said.allGroups}
          </button>
        </div>
      )}
      {groupBy && error && <p role="alert">{error.message}</p>}
      {groups?.some((group) => group.rows.length > 0) && (
        <HomeTable
          groups={groups}
          fields={fields}
          sort={search.sort}
          startAt={place.home}
          picks={picks}
          onSort={props.onSort}
          onOpen={props.onOpen}
        />
      )}
    </>
  );
}
