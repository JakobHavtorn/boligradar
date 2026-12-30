import type { AnswerPart } from "./ask";
import { texts } from "./texts";

/** A paragraph, an item or a heading, with the parts that make its text. */
export type Statement = AnswerPart[];

/** What stands below each other in an answer. */
export type Block =
  { form: "heading" | "paragraph"; statement: Statement } | { form: "list"; items: Statement[] };

/** Joins the parts of an answer to paragraphs, headings and lists. It works for the start of an answer too. */
export function blocksOf(parts: AnswerPart[]): Block[] {
  const blocks: Block[] = [];
  let open: Statement | undefined; // What the next sentence goes on in.
  for (const part of parts) {
    if (part.form === "sentence" && open) {
      open.push(part);
      continue;
    }
    const statement = [part];
    const last = blocks.at(-1);
    if (part.form === "item") {
      if (last?.form === "list") last.items.push(statement);
      else blocks.push({ form: "list", items: [statement] });
    } else {
      blocks.push({ form: part.form === "heading" ? "heading" : "paragraph", statement });
    }
    open = part.form === "heading" ? undefined : statement;
  }
  return blocks;
}

/** The first words of an item, up to a colon, that say what it is about. The rest is empty without them. */
export function splitLead(text: string): [lead: string, rest: string] {
  const lead = /^[^.:!?]{1,40}:(?=\s)/.exec(text)?.[0] ?? "";
  return [lead, text.slice(lead.length)];
}

/** What is wrong with these parts, in words, each reason once. */
export function doubtsOf(parts: AnswerPart[]): string[] {
  const numbers = [...new Set(parts.flatMap((part) => part.numbers))];
  return Object.entries(texts().doubts).flatMap(([doubt, words]) =>
    parts.some(({ doubts }) => doubts.some((one) => one === doubt)) ? [words(numbers)] : [],
  );
}
