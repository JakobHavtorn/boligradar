import type { ReactNode } from "react";

/** A line with a name and a value. With `children`, it opens to show what is behind the value. */
export function MoreLine({
  name,
  value,
  children,
}: {
  name: ReactNode;
  value: ReactNode;
  children?: ReactNode;
}) {
  const line = (
    <>
      <span>{name}</span>
      <span>{value}</span>
    </>
  );
  if (!children) return <div className="more-line">{line}</div>;
  return (
    <details className="more-line">
      <summary>{line}</summary>
      <div>{children}</div>
    </details>
  );
}
