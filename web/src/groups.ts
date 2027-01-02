import type { Field, GroupBy, HomeGroup, Search, Show } from "./api";
import { formatValue } from "./format";
import { texts } from "./texts";

export const REGION = "region";
export const TAG = "tag";

/** What to compare by when the user has not chosen: the regions, when there are several. */
export const usualGroupBy = (search: Search): GroupBy => ({
  by: search.regions.length > 1 ? REGION : "living_area",
  borders: [],
});

/** The name of a group, without the name of the field. */
export function groupName(group: HomeGroup, field: Field | undefined, by: string = ""): string {
  const { membership, value, low, high } = group;
  const said = texts().list.grouping;
  if (by === TAG && membership === "unknown") return texts().marks.noTags;
  if (membership === "unknown") return field ? said.notKnown : said.placeNotKnown;
  if (membership === "not_applicable") return said.doesNotApply;
  if (value !== null) return typeof value === "boolean" ? (value ? texts().yes : texts().no) : value;
  if (!field) return "";
  const show = (number: number) => formatValue(field, number);
  if (low === null) return high === null ? said.allKnown : said.under(show(high));
  if (high === null) return said.orMore(show(low));
  if (!field.is_whole) return said.toUnder(show(low), show(high));
  return high - low === 1 ? show(low) : said.to(show(low), show(high - 1));
}

/** Such as "26 of 42 homes fit". */
export function countText({ count, considered }: HomeGroup, show: Show): string {
  return texts().list.grouping.count(count, considered, show);
}
