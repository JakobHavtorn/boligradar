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
  if (by === TAG && membership === "unknown") return texts().marks.noTags;
  if (membership === "unknown") return field ? "Not known" : "Place not known";
  if (membership === "not_applicable") return "Does not apply";
  if (value !== null) return typeof value === "boolean" ? (value ? "Yes" : "No") : value;
  if (!field) return "";
  const show = (number: number) => formatValue(field, number);
  if (low === null) return high === null ? "All known" : `Under ${show(high)}`;
  if (high === null) return `${show(low)} or more`;
  if (!field.is_whole) return `${show(low)} to under ${show(high)}`;
  return high - low === 1 ? show(low) : `${show(low)} to ${show(high - 1)}`;
}

/** Such as "26 of 42 homes fit". */
export function countText({ count, considered }: HomeGroup, show: Show): string {
  const homes = `${count} of ${considered} ${considered === 1 ? "home" : "homes"}`;
  if (show === "news") return `${homes} new or changed`;
  if (show === "hidden") return `${homes} hidden`;
  return `${homes} ${count === 1 ? "fits" : "fit"}`;
}
