import type { Change } from "./api";
import { formatNumber } from "./format";
import { texts } from "./texts";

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
  const words = texts().home.news;
  switch (kind) {
    case "new":
      return words.new;
    case "back":
      return words.back;
    case "gone":
      return words.gone;
    case "price":
      return words.price((amount ?? 0) >= 0, formatNumber(Math.abs(amount ?? 0)));
  }
}
