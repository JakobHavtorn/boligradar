import type { ReactNode } from "react";

interface Props {
  title: string;
  text: string;
  action?: ReactNode;
  children: ReactNode;
}

export function Section({ title, text, action, children }: Props) {
  return (
    <section aria-label={title}>
      <div className="band">
        <h2>{title}</h2>
        <small>{text}</small>
        {action}
      </div>
      {children}
    </section>
  );
}
