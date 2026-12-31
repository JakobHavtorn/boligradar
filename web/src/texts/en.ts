import type { HomeType, IfUnknown, LoanType, Op } from "../api";
import type { Doubt } from "../ask";
import type { TagColour } from "../server";

/**
 * The texts of the page in English. `da.ts` must have the same keys, or the type check fails.
 * A text with values is a function. The terms follow `GLOSSARY.md`.
 */
export const en = {
  yes: "Yes",
  no: "No",
  homeTypes: {
    house: "House",
    terraced_house: "Terraced house",
    apartment: "Apartment",
    holiday_home: "Holiday home",
    cooperative_home: "Cooperative home",
    plot: "Plot",
  } satisfies Record<HomeType, string>,
  ops: {
    "<=": "at most",
    ">=": "at least",
    "=": "exactly",
    in: "one of",
    not_in: "none of",
  } satisfies Record<Op, string>,
  statuses: {
    for_sale: "For sale",
    sold: "Sold",
    gone: "No longer for sale",
  } as Partial<Record<string, string>>,
  loanTypes: { fixed: "Fixed rate", f5: "F5", f3: "F3", f1: "F1" } satisfies Record<LoanType, string>,
  ifUnknown: { flag: "show with a mark", keep: "show", exclude: "hide" } satisfies Record<IfUnknown, string>,
  inventedSource: "Invented source",
  readByModel: "The model has read this home",
  language: {
    label: "Language",
    /** Each language by its own name, so that a user who reads only one finds it. */
    names: { en: "English", da: "Dansk" },
  },
  sidebar: {
    keepOpen: "Keep the sidebar open",
    keepOpenKey: "Keep the sidebar open (b)",
    collapse: "Collapse the sidebar",
    collapseKey: "Collapse the sidebar (b)",
    searches: "Searches",
    width: "Width of the sidebar",
    back: "Back",
    backTitle: "Back to the page before",
    activity: (running: number) => (running > 0 ? `Activity: ${running} running` : "Activity"),
    conversations: "Conversations",
    allSearches: "All searches",
    askAll: "Ask about the homes of all searches",
    homesOfAll: (searches: number) => `The homes of all ${searches} searches`,
    homesOfOne: "All homes of the search",
    thisHome: "this home",
    inSearch: (search: string) => `In ${search}`,
    placeInSearch: (place: string, search: string) => `${place}, in ${search}`,
    /** What a sign beside a conversation says to a screen reader. */
    signs: { answering: ", the model answers", new: ", new answer", quiet: "" },
    lastBackup: (when: string) => `Last backup: ${when}`,
    noBackup: "No backup yet",
    secondBackup: (when: string) => `, in the second folder: ${when}`,
    noSecondBackup: ", and none in the second folder",
    model: "Model",
    reports: (waiting: number) => (waiting > 0 ? `Reports (${waiting} new)` : "Reports"),
    keys: "Keys",
    data: "Data",
    keyboard: "Keyboard",
    newSearch: "New search",
    import: "Import",
    fileOfSearch: "File with a search",
    notASearch: (file: string) => `${file} is not a search from Boligradar.`,
  },
  doubts: {
    unknown_number: (numbers: string[]) =>
      `Boligradar does not know ${numbers.length > 1 ? "these numbers" : "this number"}: ${numbers.join(", ")}`,
    no_such_quote: () => "The model gave a quote that is in no text of the home",
    no_such_photo: () => "The model named a photo that it did not look at",
    no_such_home: () => "The model named a home that it did not find in this search",
    no_search: () =>
      "The model gives a number of a search, such as a score or a cost, but does not name that search",
    no_basis: () => "The model does not say where this is from",
  } satisfies Record<Doubt, (numbers: string[]) => string>,
  tags: {
    favourite: "Favourite",
    tags: "Tags",
    star: (home: string) => `Make ${home} a favourite (f)`,
    unstar: (home: string) => `Take the star from ${home} (f)`,
    tagsOf: (home: string) => `Tags of ${home}`,
    add: "Add a tag",
    addTo: (home: string) => `Add a tag to ${home}`,
    takeAway: (tag: string) => `Take the tag ${tag} away`,
    edit: "Edit tags",
    name: "Name",
    nameOf: (tag: string) => `Name of the tag ${tag}`,
    colour: "Colour",
    colourOf: (tag: string) => `Colour of the tag ${tag}`,
    colours: {
      grey: "Grey",
      teal: "Teal",
      blue: "Blue",
      green: "Green",
      purple: "Purple",
      pink: "Pink",
    } satisfies Record<TagColour, string>,
    remove: (tag: string) => `Delete the tag ${tag}`,
    askRemove: (tag: string, homes: number) =>
      `Delete the tag "${tag}"?${homes === 0 ? "" : ` ${homes} ${homes === 1 ? "home has" : "homes have"} it.`}`,
    homes: (homes: number) => `${homes} ${homes === 1 ? "home" : "homes"}`,
    newTag: "New tag",
    make: "Add",
    none: "No tags yet besides the favourite.",
    close: "Close",
    cannotStore: (reason: string) => `Cannot store the tag. ${reason}`,
  },
  speech: {
    inDoubt: (doubt: string) => `In doubt: ${doubt}.`,
    changed: "The data has changed since this answer.",
  },
};

export type Texts = typeof en;
