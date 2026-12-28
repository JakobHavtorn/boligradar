import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useEffect, useRef } from "react";

import { send, type House } from "./api";
import { usePrivacy } from "./ask";
import { formatMoment } from "./format";
import { useModel } from "./model";
import type { NoteBook } from "./noteBook";

/** What the model prepared for a viewing. The page itself comes from the API, as one file. */
export interface Preparation {
  at: string;
  /** Whether the data has changed since. */
  is_old: boolean;
  is_private_open: boolean;
  reasons_for: number;
  reasons_against: number;
  disagreements: number;
  questions: { danish: string; english: string }[];
}

interface Props {
  search: number;
  house: House;
  notes: NoteBook;
}

/** Lets the model write a page to take to the viewing. */
export function ViewingSection({ search, house, notes }: Props) {
  const { data: model } = useModel();
  const [isPrivateOpen] = usePrivacy();
  const client = useQueryClient();
  const path = `/api/searches/${search}/homes/${house.id}/viewing`;
  const key = ["viewing", search, house.id];
  const { data: made } = useQuery({ queryKey: key, queryFn: () => send<Preparation | null>(path) });
  const { mutate, isPending, error } = useMutation({
    mutationFn: () => send<Preparation>(path, "POST", { is_private_open: isPrivateOpen }),
    onSuccess: (prepared) => {
      client.setQueryData(key, prepared);
    },
  });
  // The user can write notes while the model works, so the newest list counts.
  const newest = useRef(notes);
  useEffect(() => {
    newest.current = notes;
  });
  const prepare = () => {
    mutate(undefined, {
      onSuccess: ({ questions }) => {
        newest.current.addQuestions(questions.map((one) => one.danish));
      },
    });
  };
  if (!model) return null;
  return (
    <section aria-labelledby="viewing">
      <h2 id="viewing">Prepare a viewing</h2>
      <p>
        <small>
          One page with what speaks for and against this home, where the sources disagree, and what to ask.
          The questions also go on your list.{" "}
          {isPrivateOpen
            ? "The model gets your limits and wishes for it."
            : "The model does not get your limits and wishes, so the page only has warnings and disagreements."}
        </small>
      </p>
      {made && (
        <p>
          Made on {formatMoment(made.at)}: {made.reasons_for} for, {made.reasons_against} against,{" "}
          {made.disagreements} {made.disagreements === 1 ? "disagreement" : "disagreements"},{" "}
          {made.questions.length} questions.
          {made.is_old && <span className="doubt"> The data has changed since, so prepare it again.</span>}
        </p>
      )}
      <p className="row">
        {made && (
          <>
            <a href={`${path}/page`} target="_blank" rel="noreferrer">
              Open the page to print it
            </a>
            <a href={`${path}/page?as_file=true`} download>
              Save it as a file for your phone
            </a>
          </>
        )}
        <button disabled={!model.is_on || isPending} onClick={prepare}>
          {made ? "Prepare it again" : "Prepare a viewing"}
        </button>
      </p>
      {isPending && <p role="status">The model writes. This can take a minute.</p>}
      {!model.is_on && <small>The model is off. Switch it on under Model, at the top.</small>}
      {error && <p role="alert">{error.message}</p>}
    </section>
  );
}
