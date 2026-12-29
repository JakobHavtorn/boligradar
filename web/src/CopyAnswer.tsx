import { useMutation } from "@tanstack/react-query";

import { copyAnswer } from "./answerCopy";
import type { Field } from "./api";
import type { Exchange } from "./ask";

/** Copies an answer with its tables, for a mail. */
export function CopyAnswer({ exchange, fields }: { exchange: Exchange; fields: Map<string, Field> }) {
  const { mutate, isSuccess, error } = useMutation({ mutationFn: () => copyAnswer(exchange, fields) });
  return (
    <>
      <button
        onClick={() => {
          mutate();
        }}
      >
        Copy the answer
      </button>
      <small role="status">{isSuccess && "Copied"}</small>
      {error && <small role="alert">The browser did not allow it. {error.message}</small>}
    </>
  );
}
