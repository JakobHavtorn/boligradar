import type { AnswerPart } from "./ask";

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
  const words: Record<AnswerPart["doubts"][number], string> = {
    unknown_number: `Boligradar does not know ${numbers.length > 1 ? "these numbers" : "this number"}: ${numbers.join(", ")}`,
    no_such_quote: "The model gave a quote that is in no text of the home",
    no_such_photo: "The model named a photo that it did not look at",
    no_such_home: "The model named a home that it did not find in this search",
    no_search:
      "The model gives a number of a search, such as a score or a cost, but does not name that search",
    no_basis: "The model does not say where this is from",
  };
  return Object.entries(words).flatMap(([doubt, text]) =>
    parts.some(({ doubts }) => doubts.some((one) => one === doubt)) ? [text] : [],
  );
}
