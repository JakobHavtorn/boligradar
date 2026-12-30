import { Check, ListFilter } from "lucide-react";
import { useMarkSeen, type Evaluation, type Field, type Show } from "./api";
import { FieldValue } from "./FieldValue";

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
  if (news === 0 && show !== "news") return null;
  return (
    <section className="news" aria-label="New since your last visit">
      <div className="row">
        <b>
          {news} {news === 1 ? "home" : "homes"} with news since your last visit
        </b>
        <button
          aria-pressed={show === "news"}
          onClick={() => {
            onShow(show === "news" ? "matches" : "news");
          }}
        >
          <ListFilter /> Show only these
        </button>
        <button
          onClick={() => {
            seen.mutate();
            onShow("matches");
          }}
        >
          <Check /> Mark as seen
        </button>
      </div>
      {seen.error && <p role="alert">{seen.error.message}</p>}
      {gone.length > 0 && (
        <div className="row">
          <span>No longer for sale:</span>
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
