import type { ReactNode } from "react";

import type { Checked } from "./api";
import { formatDate } from "./format";

/** One register, with its date and credit. Without an answer it says so, and nothing else. */
export function RegisterPart({
  title,
  answer,
  children,
}: {
  title: string;
  answer: Checked<unknown> | null;
  children: ReactNode;
}) {
  return (
    <>
      <h3>{title}</h3>
      {answer ? (
        <>
          {children}
          <small>
            Read {formatDate(answer.looked_up)}. {answer.credit}
          </small>
        </>
      ) : (
        <p>Not checked yet.</p>
      )}
    </>
  );
}
