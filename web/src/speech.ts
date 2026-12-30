import { blocksOf, doubtsOf, type Statement } from "./answerForm";
import { cellsOf } from "./answerCopy";
import type { Field } from "./api";
import type { Exchange } from "./ask";
import { currentLanguage, type Language } from "./language";
import { texts } from "./texts";

export type { Language };

/** Words in one language, read without a break. */
export interface Passage {
  text: string;
  language: Language;
}

// Words that are frequent in one of the languages and do not exist in the other.
const DANISH = /[æøå]|\b(og|er|det|den|ikke|af|på|til|med|har|som|kan|fra|der|et|en|hvor|hvad|boligen)\b/giu;
const ENGLISH = /\b(the|and|is|are|it|not|of|with|this|that|has|have|which|what|you|your|does|to)\b/giu;
const QUOTED = /(["“”„»«][^"“”„»«]+["“”„»«])/u;

const countOf = (text: string, words: RegExp) => text.match(words)?.length ?? 0;

/** What to say for an answer. */
export interface Speech {
  /** The language of the answer itself. A quote in it can have another one. */
  language: Language;
  passages: Passage[];
}

/** The language of a text. Without a sign of either, it is the `usual` one. */
export function languageOf(text: string, usual: Language): Language {
  const lead = countOf(text, DANISH) - countOf(text, ENGLISH);
  return lead === 0 ? usual : lead > 0 ? "da" : "en";
}

/**
 * What to say for an answer: its text, its tables row by row, and each doubt.
 * The names of the sources are left out. A Danish quote in an English sentence is a passage of its own.
 */
export function speechOf({ parts, remarks, is_old }: Exchange, fields: Map<string, Field>): Speech {
  // The page asks the model for answers in its language. An older answer can be in the other one.
  const page = currentLanguage();
  const main = languageOf(
    parts.map(({ text }) => text.replaceAll(new RegExp(QUOTED, "gu"), "")).join(" "),
    page,
  );
  const spoken = (text: string): Passage[] =>
    text
      .split(QUOTED)
      .filter((piece) => /[\p{L}\p{N}]/u.test(piece))
      .map((piece) => ({ text: piece.trim(), language: languageOf(piece, main) }));
  // What Boligradar itself says is in the language of the page.
  const own = (text: string): Passage => ({ text, language: page });
  const passages = (statement: Statement): Passage[] => [
    ...spoken(statement.map(({ text }) => text).join(" ")),
    ...statement.flatMap((part) => {
      const [head = [], ...rows] = cellsOf(part, fields);
      const language = part.comparison ? main : page;
      return rows.map(([name = "", ...cells]) => ({
        text: `${name}: ${cells.map((cell, at) => `${head[at + 1] ?? ""} ${cell}`.trim()).join(", ")}.`,
        language,
      }));
    }),
    ...doubtsOf(statement).map((doubt) => own(texts().speech.inDoubt(doubt))),
  ];
  const all = [
    ...blocksOf(parts).flatMap((block) =>
      block.form === "list" ? block.items.flatMap(passages) : passages(block.statement),
    ),
    ...remarks.map(own),
    ...(is_old ? [own(texts().speech.changed)] : []),
  ];
  return { language: main, passages: all };
}

/** The voice for a language that runs on this computer. A voice of a web service would get the answer. */
export function voiceFor(
  language: Language,
  voices: SpeechSynthesisVoice[],
): SpeechSynthesisVoice | undefined {
  const fitting = voices.filter(
    ({ localService, lang }) => localService && lang.toLowerCase().startsWith(language),
  );
  // The first voices of macOS in the alphabet are jokes, so a voice that is known to be plain goes first.
  return (
    fitting.find((voice) => voice.default) ??
    fitting.find(({ name }) => /^(Samantha|Daniel|Karen|Sara)\b/.test(name)) ??
    fitting[0]
  );
}
