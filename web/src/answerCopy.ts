import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { headingOf, shownValue } from "./AnswerTable";
import { streetOf } from "./NamedText";

type Cells = string[][];

/** What is wrong with a part of an answer, in words. */
export function doubtsOf({ doubts, numbers }: AnswerPart): string[] {
  const words: Record<AnswerPart["doubts"][number], string> = {
    unknown_number: `Boligradar does not know this number: ${numbers.join(", ")}`,
    no_such_quote: "The model gave a quote that is in no text of the home",
    no_such_photo: "The model named a photo that it did not look at",
    no_such_home: "The model named a home that it did not find in this search",
    no_search:
      "The model gives a number of a search, such as a score or a cost, but does not name that search",
    no_basis: "The model does not say where this is from",
  };
  return Object.entries(words).flatMap(([doubt, text]) =>
    doubts.some((one) => one === doubt) ? [text] : [],
  );
}

function cellsOf({ table, comparison }: AnswerPart, fields: Map<string, Field>): Cells {
  if (comparison) return [comparison.columns, ...comparison.rows];
  if (!table) return [];
  return [
    ["Home", ...table.fields.map((key) => headingOf(key, fields.get(key)))],
    ...table.rows.map(({ home, values }) => [
      streetOf(home),
      ...table.fields.map((key, at) => shownValue(values[at] ?? null, fields.get(key))),
    ]),
  ];
}

const escaped = (text: string) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");

const htmlTable = ([head = [], ...rows]: Cells) => {
  const row = (cells: string[], tag: string) =>
    `<tr>${cells.map((cell) => `<${tag} align="left">${escaped(cell)}</${tag}>`).join("")}</tr>`;
  return `<table cellpadding="4">${row(head, "th")}${rows.map((cells) => row(cells, "td")).join("")}</table>`;
};

/** An answer for a mail: as plain text, and with real tables. What is in doubt goes with it. */
export function answerForMail({ question, parts }: Exchange, fields: Map<string, Field>) {
  const text = [question];
  const html = [`<p><b>${escaped(question)}</b></p>`];
  for (const part of parts) {
    const cells = cellsOf(part, fields);
    const doubts = doubtsOf(part).map((doubt) => `(${doubt})`);
    const said = [part.text, ...doubts].join(" ");
    text.push([said, ...cells.map((row) => row.join("\t"))].join("\n"));
    html.push(`<p>${escaped(said)}</p>`);
    if (cells.length > 0) html.push(htmlTable(cells));
  }
  return { text: text.join("\n\n"), html: html.join("") };
}

export async function copyAnswer(exchange: Exchange, fields: Map<string, Field>) {
  const { text, html } = answerForMail(exchange, fields);
  await navigator.clipboard.write([
    new ClipboardItem({
      "text/plain": new Blob([text], { type: "text/plain" }),
      "text/html": new Blob([html], { type: "text/html" }),
    }),
  ]);
}
