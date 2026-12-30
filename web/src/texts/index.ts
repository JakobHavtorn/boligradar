import { currentLanguage } from "../language";
import { da } from "./da";
import { en, type Texts } from "./en";

export type { Texts };

const ALL = { en, da };

/** The texts in the language that the page shows. The page renders again from the start when it changes. */
export const texts = (): Texts => ALL[currentLanguage()];
