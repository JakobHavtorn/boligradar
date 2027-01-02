import type { Field, GroupBy, Search } from "./api";
import { useGroups } from "./api";
import { GroupChoice } from "./GroupChoice";
import { GroupColumns } from "./GroupColumns";
import { REGION, usualGroupBy } from "./groups";
import type { Picks } from "./picks";
import { texts } from "./texts";
import { useDebounced } from "./useDebounced";

const BEST = 3;

interface Props {
  id: number;
  search: Search;
  fields: Map<string, Field>;
  /** `null` when the user has not chosen what to compare by. */
  groupBy: GroupBy | null;
  startAt: number | null;
  picks: Picks;
  onGroupBy: (groupBy: GroupBy) => void;
  onOpen: (home: number) => void;
  onShowAll: (groupBy: GroupBy, group: string) => void;
}

/** The homes of a search in groups beside each other. */
export function GroupsView(props: Props) {
  const { id, search, fields, startAt, picks, onGroupBy, onOpen, onShowAll } = props;
  const isWithoutRegions = props.groupBy?.by === REGION && search.regions.length === 0;
  const groupBy = props.groupBy && !isWithoutRegions ? props.groupBy : usualGroupBy(search);
  const asked = { ...groupBy, rows: BEST, only: null, show: "matches" } as const;
  const { data, error } = useGroups(id, useDebounced(search, 60), asked);
  return (
    <>
      <GroupChoice
        label={texts().list.grouping.compareBy}
        search={search}
        fields={fields}
        groupBy={groupBy}
        borders={data?.borders ?? []}
        onChange={(chosen) => {
          if (chosen) onGroupBy(chosen);
        }}
      />
      {error && <p role="alert">{error.message}</p>}
      {data && (
        <GroupColumns
          search={search}
          groups={data.groups}
          field={fields.get(groupBy.by)}
          by={groupBy.by}
          fields={fields}
          startAt={startAt}
          picks={picks}
          onOpen={onOpen}
          onShowAll={(group) => {
            onShowAll(groupBy, group);
          }}
        />
      )}
    </>
  );
}
