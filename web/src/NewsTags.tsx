import type { Change } from "./api";
import { formatNumber } from "./format";

/** What happened to a home since the user last pressed "Mark as seen". */
export function NewsTags({ news }: { news: Change[] }) {
  if (news.length === 0) return null;
  return (
    <span className="tags">
      {news.map((change) => (
        <span key={change.kind} className={`tag ${change.kind}`}>
          {describe(change)}
        </span>
      ))}
    </span>
  );
}

function describe({ kind, amount }: Change): string {
  switch (kind) {
    case "new":
      return "New";
    case "back":
      return "Back on the market";
    case "gone":
      return "Gone";
    case "price":
      return `Price ${(amount ?? 0) < 0 ? "down" : "up"} ${formatNumber(Math.abs(amount ?? 0))} kr.`;
  }
}
