/** Where the user is in a list of homes, so that they can come back to it. */
export interface ListPlace {
  home: number | null;
  /** How many rows the list shows. */
  rows: number;
  /** Whether the list shows the homes that the limits hide. */
  hidden: boolean;
}

export const ROWS = 100;
export const TOP: ListPlace = { home: null, rows: ROWS, hidden: false };

/** The place with another home, and with enough rows to show it. */
export const moveTo = (place: ListPlace, home: number, index: number): ListPlace => ({
  ...place,
  home,
  rows: Math.max(place.rows, Math.ceil((index + 1) / ROWS) * ROWS),
});
