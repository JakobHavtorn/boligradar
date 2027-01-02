import { useState } from "react";

import type { House } from "./api";
import {
  DOCUMENT_KINDS,
  fileOf,
  pictureOf,
  useDocuments,
  type Finding,
  type HomeDocument,
} from "./documents";
import { formatDate } from "./format";
import { mailto } from "./mail";
import { useModel } from "./model";

const WHY_UNREAD = {
  no_text: "no text, so only a picture can show it",
  too_long: "after the longest part that Boligradar reads",
  bad_reply: "the model gave no answer that we could use",
};

type Actions = ReturnType<typeof useDocuments>;

/** The papers that the user adds to a home, and what a model found in them. */
export function DocumentSection({ house }: { house: House }) {
  const { data: model } = useModel();
  const actions = useDocuments(house.id);
  const hasBuilding = house.home_type !== "plot"; // Nobody reports on the condition of a plot.
  const states = DOCUMENT_KINDS.filter(({ warns }) => warns && hasBuilding).map((one) => ({
    ...one,
    state: stateOf(house.documents.filter(({ kind }) => kind === one.kind)),
  }));
  const missing = states.filter(({ state }) => state === "not checked");
  const partly = states.filter(({ state }) => state === "partly checked");
  const advice = new Set(house.documents.filter(({ reading }) => reading).map((one) => one.advice));
  return (
    <>
      {missing.length > 0 && (
        <p>
          <span className="unknown">Serious remarks are not checked:</span>{" "}
          {missing
            .map(({ name, danish }) => `no model has read the ${name.toLowerCase()} (${danish})`)
            .join(", and ")}
          .
        </p>
      )}
      {partly.length > 0 && (
        <p>
          <span className="unknown">Serious remarks are partly checked:</span> the model did not read all of
          the {partly.map(({ name, danish }) => `${name.toLowerCase()} (${danish})`).join(" and the ")}, or it
          gave no real quote.
        </p>
      )}
      {hasBuilding && <AskForReports house={house} />}
      {house.documents.map((document) => (
        <Document key={document.id} document={document} actions={actions} isModelOn={!!model?.is_on} />
      ))}
      <AddForm
        actions={actions}
        provider={model?.account?.provider ?? "the provider of the model"}
        isModelOn={!!model?.is_on}
      />
      {advice.size > 0 && (
        <small>
          This is no {[...advice].join(" or ")} advice. A model can miss something, so read the document
          yourself before you buy.
        </small>
      )}
    </>
  );
}

/** The ways to ask the estate agent for the reports. The tool itself sends nothing. */
function AskForReports({ house }: { house: House }) {
  const { listing, street, postcode, city } = house;
  const address = `${street}, ${postcode} ${city}`;
  const subject = `Tilstandsrapport og elinstallationsrapport for ${address}`;
  const body = [
    "Hej",
    "",
    `Jeg er interesseret i boligen ${address}${listing.case_number ? ` (sag ${listing.case_number})` : ""}.`,
    "Vil I sende mig tilstandsrapporten og elinstallationsrapporten?",
    "",
    "Venlig hilsen",
  ].join("\n");
  const mail = mailto(listing.email, subject, body);
  return (
    <p className="row">
      <a href={listing.url} target="_blank" rel="noreferrer">
        Get the reports
      </a>
      <a href={mail}>Write to the agent</a>
      <small>
        {listing.email
          ? "Opens the page of the agent, or an email in Danish in your own mail program. "
          : "Opens the page of the agent, or an email in Danish with no recipient, because we know no " +
            "address of the agent. Write the address in your mail program. "}
        Boligradar sends nothing. Save the reports in the folder under Reports, and Boligradar suggests this
        home.
      </small>
    </p>
  );
}

/** How many pages of a document the model has read. */
const countRead = ({ pages, reading }: HomeDocument) =>
  reading ? pages - reading.unread.flatMap((one) => one.pages).length : 0;

/** Whether a model has checked these documents of one kind for serious remarks. */
function stateOf(documents: HomeDocument[]): "checked" | "partly checked" | "not checked" {
  if (documents.every((one) => countRead(one) === 0)) return "not checked";
  const isWhole = documents.every(
    (one) => one.reading && countRead(one) === one.pages && one.reading.unproven.length === 0,
  );
  return isWhole ? "checked" : "partly checked";
}

function AddForm(props: { actions: Actions; provider: string; isModelOn: boolean }) {
  const { actions, provider, isModelOn } = props;
  const [kind, setKind] = useState<string>(DOCUMENT_KINDS[0].kind);
  const { mutate, isPending, error } = actions.add;
  return (
    <>
      <p>
        <small>
          Such papers can name people, such as the seller, the inspector or a neighbour. The file stays on
          this computer.{" "}
          {isModelOn
            ? `The model is on, so it reads each file that you add, and the text goes to ${provider}.`
            : `The model is off. When you switch it on, it reads each file here, and the text goes to ${provider}.`}
        </small>
      </p>
      <p className="row">
        <select
          aria-label="Kind of document"
          value={kind}
          onChange={(event) => {
            setKind(event.target.value);
          }}
        >
          {DOCUMENT_KINDS.map((one) => (
            <option key={one.kind} value={one.kind}>
              {one.name} ({one.danish})
            </option>
          ))}
        </select>
        <input
          type="file"
          aria-label="Add a PDF file"
          accept="application/pdf,.pdf"
          disabled={isPending}
          onChange={({ target }) => {
            const file = target.files?.[0];
            if (file) mutate({ kind, file });
            target.value = "";
          }}
        />
      </p>
      {error && <p role="alert">{error.message}</p>}
    </>
  );
}

function Document({
  document,
  actions,
  isModelOn,
}: {
  document: HomeDocument;
  actions: Actions;
  isModelOn: boolean;
}) {
  const { id, label, name, pages, reading } = document;
  const [hasPictures, setHasPictures] = useState(reading?.has_pictures ?? false);
  const isUnclear = reading?.findings.some(({ grade }) => !grade) && document.has_grades;
  const isPictureNeeded =
    !!reading &&
    !reading.has_pictures &&
    (isUnclear || reading.unread.some(({ reason }) => reason === "no_text"));
  const problem = actions.read.error?.message ?? document.problem;
  return (
    <article className="document" aria-label={`${label}: ${name}`}>
      <h3>{label}</h3>
      <p>
        <a href={fileOf(document)} target="_blank" rel="noreferrer">
          {name}
        </a>
        , {pages === 1 ? "1 page" : `${pages} pages`}
        {document.url && `, fetched from Plandata.dk on ${formatDate(document.added)}`}
        {document.part && `, about ${document.part === "common" ? "the common property" : "the apartment"}`}
      </p>
      {document.period_start && (
        <p>
          Valid from {formatDate(document.period_start)}
          {document.period_end && ` to ${formatDate(document.period_end)}`}.
        </p>
      )}
      {document.is_replaced && (
        <p className="unknown">A newer report counts instead. The model does not use this one.</p>
      )}
      {reading?.findings.length === 0 && countRead(document) > 0 && (
        <p>The model found nothing in the pages that it read.</p>
      )}
      {reading && reading.findings.length > 0 && (
        <ul className="findings">
          {reading.findings.map((one, index) => (
            <FindingRow key={index} finding={one} document={document} />
          ))}
        </ul>
      )}
      {reading?.unread.map(({ reason, pages: some }) => (
        <p key={reason}>
          <span className="unknown">Not read:</span> {inWords(some)} ({WHY_UNREAD[reason]}).
        </p>
      ))}
      {reading && reading.unproven.length > 0 && (
        <p>
          <span className="unknown">Look yourself at {inWords(reading.unproven)}:</span> the model found
          something there, but gave no real quote.
        </p>
      )}
      {document.is_reading ? (
        <p className="row" role="status">
          The model reads this document: {document.pages_read} of {pages} pages.
          <button
            onClick={() => {
              actions.stop.mutate(id);
            }}
          >
            Stop
          </button>
        </p>
      ) : (
        <p className="row">
          <button
            disabled={!isModelOn || actions.read.isPending}
            onClick={() => {
              actions.read.mutate({ id, hasPictures });
            }}
          >
            {reading ? "Read it again" : "Let the model read it"}
          </button>
          <label>
            <input
              type="checkbox"
              checked={hasPictures}
              onChange={(event) => {
                setHasPictures(event.target.checked);
              }}
            />
            Also send pictures of pages, where the text is not enough
          </label>
          <button
            aria-label={`Remove ${name}`}
            onClick={() => {
              if (window.confirm(`Remove "${name}", and what the model found in it?`))
                actions.remove.mutate(id);
            }}
          >
            Remove
          </button>
          {!isModelOn && <small>The model is off. Switch it on under Model, at the top.</small>}
        </p>
      )}
      {isPictureNeeded && !document.is_reading && (
        <p>
          <small>
            {isUnclear
              ? "Some grades are only drawn signs. Allow pictures and read it again to get them."
              : "Allow pictures and read it again to get the pages without text."}
          </small>
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {reading && countRead(document) > 0 && (
        <p>
          <small>
            Read on {formatDate(reading.at)} by {reading.model}.
          </small>
        </p>
      )}
    </article>
  );
}

function FindingRow({ finding, document }: { finding: Finding; document: HomeDocument }) {
  const { about, quote, page, grade } = finding;
  const isLessCertain = finding.is_seen || grade?.is_seen;
  return (
    <li>
      <b>{about}</b>
      {grade && <span className={grade.is_most_serious ? "red-flag" : "tag"}>{grade.label}</span>}
      {!grade && document.has_grades && <span className="unknown">Grade not clear, see the page</span>}
      <a href={fileOf(document, page)} target="_blank" rel="noreferrer">
        Page {page}
      </a>
      <q lang="da">{quote}</q>
      {isLessCertain && (
        <details>
          <summary>
            {finding.is_seen ? "Read" : "Grade read"} from a picture of the page, so it is less certain
          </summary>
          <img src={pictureOf(document, page)} alt={`Page ${page} of ${document.name}`} loading="lazy" />
        </details>
      )}
    </li>
  );
}

function inWords(pages: number[]): string {
  return pages.length === 1 ? `page ${pages[0]}` : `pages ${pages.join(", ")}`;
}
