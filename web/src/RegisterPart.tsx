import type { ReactNode } from "react";

import type { Checked } from "./api";
import { formatDate } from "./format";
import { texts } from "./texts";
import { notFoundInRegister } from "./unknown";

/** One register, with its date and credit. Without an answer it says so, and nothing else. */
export function RegisterPart({
  title,
  answer,
  canCheck,
  children,
}: {
  title: string;
  answer: Checked<unknown> | null;
  /** Whether the address register has found the home, so that the other registers can be asked. */
  canCheck: boolean;
  children: ReactNode;
}) {
  return (
    <>
      <h3>{title}</h3>
      {answer ? (
        <>
          {children}
          <small>
            {texts().home.registerPart.read(formatDate(answer.looked_up))}. {answer.credit}
          </small>
        </>
      ) : (
        <p>{canCheck ? texts().home.registerPart.notChecked : notFoundInRegister()}</p>
      )}
    </>
  );
}
