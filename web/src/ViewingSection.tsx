import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useEffect, useRef } from "react";

import { send, type House } from "./api";
import { usePrivacy } from "./ask";
import { formatMoment } from "./format";
import { useModel } from "./model";
import type { NoteBook } from "./noteBook";
import { texts } from "./texts";
import type { PreparationView } from "./server";

/** What the model prepared for a viewing. The page itself comes from the API, as one file. */
export type Preparation = PreparationView;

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
  const words = texts().home.viewing;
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
    <>
      <p>
        <small>
          {words.about}
          {isPrivateOpen ? words.withLimits : words.withoutLimits}
        </small>
      </p>
      {made && (
        <p>
          {words.made(
            formatMoment(made.at),
            made.reasons_for,
            made.reasons_against,
            words.disagreement(made.disagreements),
            made.questions.length,
          )}
          {made.is_old && <span className="doubt">{words.isOld}</span>}
        </p>
      )}
      <p className="row">
        {made && (
          <>
            <a href={`${path}/page`} target="_blank" rel="noreferrer">
              {words.open}
            </a>
            <a href={`${path}/page?as_file=true`} download>
              {words.save}
            </a>
          </>
        )}
        <button disabled={!model.is_on || isPending} onClick={prepare}>
          {made ? words.again : words.prepare}
        </button>
      </p>
      {isPending && <p role="status">{words.writes}</p>}
      {!model.is_on && <small>{texts().home.modelOff}</small>}
      {error && <p role="alert">{error.message}</p>}
    </>
  );
}
