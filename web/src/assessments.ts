import type { Assessment } from "./api";
import { texts } from "./texts";

/** A rating is a place in this list. */
export const ratingNames = () => [texts().no, texts().common.maybe, texts().yes];

/** The rating of a person that counts for the score. The list has the newest assessment first. */
export const newestRating = (all: Assessment[], person: string): number | null =>
  all.find((one) => one.person === person && one.rating !== null)?.rating ?? null;

const ME = "boligradar:my-name";

/** The name that this browser signed with the last time. */
export const readMyName = () => localStorage.getItem(ME) ?? "";

export const keepMyName = (name: string) => {
  localStorage.setItem(ME, name);
};
