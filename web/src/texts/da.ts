import type { Texts } from "./en";

/** The texts of the page in Danish. The terms follow `GLOSSARY.md`. */
export const da: Texts = {
  yes: "Ja",
  no: "Nej",
  homeTypes: {
    house: "Villa",
    terraced_house: "Rækkehus",
    apartment: "Ejerlejlighed",
    holiday_home: "Fritidshus",
    cooperative_home: "Andelsbolig",
    plot: "Grund",
  },
  ops: {
    "<=": "højst",
    ">=": "mindst",
    "=": "præcis",
    in: "en af",
    not_in: "ingen af",
  },
  statuses: {
    for_sale: "Til salg",
    sold: "Solgt",
    gone: "Ikke længere til salg",
  },
  loanTypes: { fixed: "Fast rente", f5: "F5", f3: "F3", f1: "F1" },
  ifUnknown: { flag: "vis med et mærke", keep: "vis", exclude: "skjul" },
  inventedSource: "Opdigtet kilde",
  language: {
    label: "Sprog",
    names: { en: "English", da: "Dansk" },
  },
  sidebar: {
    keepOpen: "Hold sidepanelet åbent",
    keepOpenKey: "Hold sidepanelet åbent (b)",
    collapse: "Fold sidepanelet sammen",
    collapseKey: "Fold sidepanelet sammen (b)",
    searches: "Søgninger",
    width: "Bredde på sidepanelet",
    back: "Tilbage",
    backTitle: "Tilbage til siden før",
    model: "Model",
    reports: (waiting: number) => (waiting > 0 ? `Rapporter (${waiting} nye)` : "Rapporter"),
    keys: "Nøgler",
    data: "Data",
    keyboard: "Tastatur",
    newSearch: "Ny søgning",
    import: "Importér",
    fileOfSearch: "Fil med en søgning",
    notASearch: (file: string) => `${file} er ikke en søgning fra Boligradar.`,
  },
  doubts: {
    unknown_number: (numbers: string[]) =>
      `Boligradar kender ikke ${numbers.length > 1 ? "disse tal" : "dette tal"}: ${numbers.join(", ")}`,
    no_such_quote: () => "Modellen gav et citat, som ikke står i nogen tekst om boligen",
    no_such_photo: () => "Modellen nævnte et foto, som den ikke så på",
    no_such_home: () => "Modellen nævnte en bolig, som den ikke fandt i denne søgning",
    no_search: () =>
      "Modellen giver et tal fra en søgning, fx en score eller en udgift, men nævner ikke søgningen",
    no_basis: () => "Modellen siger ikke, hvor det kommer fra",
  },
  speech: {
    inDoubt: (doubt: string) => `Usikkert: ${doubt}.`,
    changed: "Dataene er ændret siden dette svar.",
  },
};
