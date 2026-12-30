import { Check, Copy } from "lucide-react";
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
        aria-label="Copy the answer"
        title={isSuccess ? "Copied" : "Copy the answer"}
        onClick={() => {
          mutate();
        }}
      >
        {isSuccess ? <Check /> : <Copy />}
      </button>
      <span role="status" className="visually-hidden">
        {isSuccess && "Copied"}
      </span>
      {error && <small role="alert">The browser did not allow it. {error.message}</small>}
    </>
  );
}
