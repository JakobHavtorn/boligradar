import { useState } from "react";
import { write } from "./texts";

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
import { texts } from "./texts";

type Actions = ReturnType<typeof useDocuments>;
/** The kinds whose serious remarks the page warns about. */
type WarnsKind = Extract<(typeof DOCUMENT_KINDS)[number], { warns: true }>;

/** The papers that the user adds to a home, and what a model found in them. */
export function DocumentSection({ house }: { house: House }) {
  const { data: model } = useModel();
  const words = texts().home.documents;
  const actions = useDocuments(house.id);
  const hasBuilding = house.home_type !== "plot"; // Nobody reports on the condition of a plot.
  const warns = DOCUMENT_KINDS.filter((one): one is WarnsKind => one.warns && hasBuilding);
  const states = warns.map((one) => ({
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
          <span className="unknown">{words.notChecked}</span>{" "}
          {words.noneRead(missing.map((one) => words.unread[one.kind](one.danish)))}
        </p>
      )}
      {partly.length > 0 && (
        <p>
          <span className="unknown">{words.partlyChecked}</span>{" "}
          {words.partlyOf(partly.map((one) => words.partlyNames[one.kind](one.danish)))}
        </p>
      )}
      {hasBuilding && <AskForReports house={house} />}
      {house.documents.map((document) => (
        <Document key={document.id} document={document} actions={actions} isModelOn={!!model?.is_on} />
      ))}
      <AddForm
        actions={actions}
        provider={model?.account?.provider ?? words.providerFallback}
        isModelOn={!!model?.is_on}
      />
      {advice.size > 0 && <small>{words.notAdvice([...advice].map(write).join(" or "))}</small>}
    </>
  );
}

/** The ways to ask the estate agent for the reports. The tool itself sends nothing. */
function AskForReports({ house }: { house: House }) {
  const { listing, street, postcode, city } = house;
  const words = texts().home.documents;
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
  const mailWords = texts().home.agentMail;
  return (
    <p className="row">
      <a href={listing.url} target="_blank" rel="noreferrer">
        {words.getReports}
      </a>
      <a href={mail}>{mailWords.write}</a>
      <small>
        {listing.email
          ? mailWords.reportsWithRecipient(listing.shop ?? listing.agent)
          : mailWords.reportsWithoutRecipient}{" "}
        {mailWords.sendsNothing} {words.saveUnderReports}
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
  const words = texts().home.documents;
  const [kind, setKind] = useState<string>(DOCUMENT_KINDS[0].kind);
  const { mutate, isPending, error } = actions.add;
  return (
    <>
      <p>
        <small>
          {words.privacyLead} {isModelOn ? words.privacyOn(provider) : words.privacyOff(provider)}
        </small>
      </p>
      <p className="row">
        <select
          aria-label={words.kindOf}
          value={kind}
          onChange={(event) => {
            setKind(event.target.value);
          }}
        >
          {DOCUMENT_KINDS.map((one) => (
            <option key={one.kind} value={one.kind}>
              {words.option(words.kinds[one.kind], one.danish)}
            </option>
          ))}
        </select>
        <input
          type="file"
          aria-label={words.addPdf}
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
  const words = texts().home.documents;
  const [hasPictures, setHasPictures] = useState(reading?.has_pictures ?? false);
  const isUnclear = reading?.findings.some(({ grade }) => !grade) && document.has_grades;
  const isPictureNeeded =
    !!reading &&
    !reading.has_pictures &&
    (isUnclear || reading.unread.some(({ reason }) => reason === "no_text"));
  const problem = actions.read.error?.message ?? (document.problem && write(document.problem));
  return (
    <article className="document" aria-label={`${write(label)}: ${name}`}>
      <h3>{write(label)}</h3>
      <p>
        <a href={fileOf(document)} target="_blank" rel="noreferrer">
          {name}
        </a>
        , {pages === 1 ? words.onePage : words.manyPages(pages)}
        {document.url && words.fetched(formatDate(document.added))}
        {document.part && words.aboutPart(document.part)}
      </p>
      {document.period_start && (
        <p>
          {words.valid(
            formatDate(document.period_start),
            document.period_end && formatDate(document.period_end),
          )}
        </p>
      )}
      {document.is_replaced && <p className="unknown">{words.replaced}</p>}
      {reading?.findings.length === 0 && countRead(document) > 0 && <p>{words.foundNothing}</p>}
      {reading && reading.findings.length > 0 && (
        <ul className="findings">
          {reading.findings.map((one, index) => (
            <FindingRow key={index} finding={one} document={document} />
          ))}
        </ul>
      )}
      {reading?.unread.map(({ reason, pages: some }) => (
        <p key={reason}>
          <span className="unknown">{words.notRead}</span> {inWords(some)} ({words.whyUnread[reason]}).
        </p>
      ))}
      {reading && reading.unproven.length > 0 && (
        <p>
          <span className="unknown">{words.lookYourself(inWords(reading.unproven))}</span>{" "}
          {words.lookYourselfRest}
        </p>
      )}
      {document.is_reading ? (
        <p className="row" role="status">
          {words.reads(document.pages_read, pages)}
          <button
            onClick={() => {
              actions.stop.mutate(id);
            }}
          >
            {words.stop}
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
            {reading ? words.readAgain : words.letModelRead}
          </button>
          <label>
            <input
              type="checkbox"
              checked={hasPictures}
              onChange={(event) => {
                setHasPictures(event.target.checked);
              }}
            />
            {words.sendPictures}
          </label>
          <button
            aria-label={words.removeAria(name)}
            onClick={() => {
              if (window.confirm(words.askRemove(name))) actions.remove.mutate(id);
            }}
          >
            {words.remove}
          </button>
          {!isModelOn && <small>{texts().home.modelOff}</small>}
        </p>
      )}
      {isPictureNeeded && !document.is_reading && (
        <p>
          <small>{isUnclear ? words.picturesAdvice.unclear : words.picturesAdvice.noText}</small>
        </p>
      )}
      {problem && <p role="alert">{problem}</p>}
      {reading && countRead(document) > 0 && (
        <p>
          <small>{texts().home.registers.readBy(formatDate(reading.at), reading.model)}</small>
        </p>
      )}
    </article>
  );
}

function FindingRow({ finding, document }: { finding: Finding; document: HomeDocument }) {
  const { about, quote, page, grade } = finding;
  const words = texts().home.documents;
  const isLessCertain = finding.is_seen || grade?.is_seen;
  return (
    <li>
      <b>{about}</b>
      {grade && <span className={grade.is_most_serious ? "red-flag" : "tag"}>{write(grade.label)}</span>}
      {!grade && document.has_grades && <span className="unknown">{words.gradeUnclear}</span>}
      <a href={fileOf(document, page)} target="_blank" rel="noreferrer">
        {words.pageLink(page)}
      </a>
      <q lang="da">{quote}</q>
      {isLessCertain && (
        <details>
          <summary>{finding.is_seen ? words.fromAPhoto.read : words.fromAPhoto.grade}</summary>
          <img src={pictureOf(document, page)} alt={words.pageOf(page, document.name)} loading="lazy" />
        </details>
      )}
    </li>
  );
}

function inWords(pages: number[]): string {
  const words = texts().home.documents;
  return pages.length === 1 ? words.page(pages[0] ?? 0) : words.pages(pages.join(", "));
}
