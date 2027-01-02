import { Check, Copy } from "lucide-react";
import { useMutation } from "@tanstack/react-query";

import { copyAnswer } from "./answerCopy";
import type { Field } from "./api";
import type { Exchange } from "./ask";
import { texts } from "./texts";

/** Copies an answer with its tables, for a mail. */
export function CopyAnswer({ exchange, fields }: { exchange: Exchange; fields: Map<string, Field> }) {
  const words = texts().home.copy;
  const { mutate, isSuccess, error } = useMutation({ mutationFn: () => copyAnswer(exchange, fields) });
  return (
    <>
      <button
        aria-label={words.label}
        title={isSuccess ? words.copied : words.label}
        onClick={() => {
          mutate();
        }}
      >
        {isSuccess ? <Check /> : <Copy />}
      </button>
      <span role="status" className="visually-hidden">
        {isSuccess && words.copied}
      </span>
      {error && <small role="alert">{words.refused(error.message)}</small>}
    </>
  );
}
