import { blocksOf, doubtsOf, type Statement } from "./answerForm";
import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { headingOf, shownValue } from "./AnswerTable";
import { streetOf } from "./NamedText";
import { texts } from "./texts";

type Cells = string[][];

/** The table of a part, with the names of the columns first. It is empty without a table. */
export function cellsOf({ table, comparison }: AnswerPart, fields: Map<string, Field>): Cells {
  if (comparison) return [comparison.columns, ...comparison.rows];
  if (!table) return [];
  return [
    [texts().home.answerTable.home, ...table.fields.map((key) => headingOf(key, fields.get(key)))],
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

/** An answer for a mail: as plain text, and with real lists and tables. What is in doubt goes with it. */
export function answerForMail({ question, parts }: Exchange, fields: Map<string, Field>) {
  const wordsOf = (statement: Statement) =>
    statement
      .flatMap((part) => [part.text, ...doubtsOf([part]).map((doubt) => `(${doubt})`)])
      .filter(Boolean)
      .join(" ");
  const tablesOf = (statement: Statement) =>
    statement.map((part) => cellsOf(part, fields)).filter((cells) => cells.length > 0);
  const textOf = (statement: Statement, start = "") =>
    [
      start + wordsOf(statement),
      ...tablesOf(statement)
        .flat()
        .map((row) => row.join("\t")),
    ].join("\n");
  const htmlOf = (statement: Statement, tag: string) =>
    `<${tag}>${escaped(wordsOf(statement))}</${tag}>${tablesOf(statement).map(htmlTable).join("")}`;

  const blocks = blocksOf(parts);
  const text = blocks.map((block) =>
    block.form === "list"
      ? block.items.map((item) => textOf(item, "- ")).join("\n")
      : textOf(block.statement),
  );
  const html = blocks.map((block) => {
    if (block.form === "list") return `<ul>${block.items.map((item) => htmlOf(item, "li")).join("")}</ul>`;
    return htmlOf(block.statement, block.form === "heading" ? "h4" : "p");
  });
  return {
    text: [question, ...text].join("\n\n"),
    html: [`<p><b>${escaped(question)}</b></p>`, ...html].join(""),
  };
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
