import { currentLanguage } from "../language";
import type { Sentence } from "../server";
import { da } from "./da";
import { en, type ServerText, type Texts } from "./en";

export type { ServerText, Texts };

const ALL = { en, da };

/** The texts in the language that the page shows. The page renders again from the start when it changes. */
export const texts = (): Texts => ALL[currentLanguage()];

/**
 * A sentence of the server, in the language that the page shows. The server sends only the key and the
 * values; the words stand in `texts().server`.
 */
export function write(sentence: Sentence): string {
  const template: ServerText = texts().server[sentence.key];
  return typeof template === "string" ? template : template(...sentence.values);
}
