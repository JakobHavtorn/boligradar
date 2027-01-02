import { Check, ListFilter } from "lucide-react";
import { useMarkSeen, type Evaluation, type Field, type Show } from "./api";
import { FieldValue } from "./FieldValue";
import { texts } from "./texts";

interface Props {
  search: number;
  evaluation: Evaluation;
  fields: Map<string, Field>;
  show: Show;
  onShow: (show: Show) => void;
  onOpen: (home: number) => void;
}

/** What is new since the last visit. The marks stay until the user presses "Mark as seen". */
export function NewsBar({ search, evaluation, fields, show, onShow, onOpen }: Props) {
  const seen = useMarkSeen(search);
  const { news, gone } = evaluation;
  const price = fields.get("price");
  const said = texts().list.news;
  if (news === 0 && show !== "news") return null;
  return (
    <section className="news" aria-label={said.name}>
      <div className="row">
        <b>{said.count(news)}</b>
        <button
          aria-pressed={show === "news"}
          onClick={() => {
            onShow(show === "news" ? "matches" : "news");
          }}
        >
          <ListFilter /> {said.onlyThese}
        </button>
        <button
          onClick={() => {
            seen.mutate();
            onShow("matches");
          }}
        >
          <Check /> {said.markSeen}
        </button>
      </div>
      {seen.error && <p role="alert">{seen.error.message}</p>}
      {gone.length > 0 && (
        <div className="row">
          <span>{said.noLonger}</span>
          {gone.map((home) => (
            <button
              key={home.id}
              className="link"
              onClick={() => {
                onOpen(home.id);
              }}
            >
              {home.street}, {home.city}, {price && <FieldValue field={price} home={home} />}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
