import type { EvidenceView } from "./server";
import { texts, write } from "./texts";

/** The evidence that a fact rests on: quotes of the texts, photos, and findings of the reports. */
export function Evidence({ pieces }: { pieces: EvidenceView[] }) {
  const words = texts().home.reading.evidence;
  return (
    <small className="evidence">
      {pieces.map((one, at) => (
        <span key={at} className="one-evidence">
          {one.source != null && one.quote != null && (
            <>
              {words.quote(one.source)} <q lang="da">{one.quote}</q>
            </>
          )}
          {one.photo != null && (
            <a href={one.photo} target="_blank" rel="noreferrer">
              <img src={one.photo} alt={words.photo} />
            </a>
          )}
          {one.photo == null && one.caption != null && <span className="unknown">{words.photoGone}</span>}
          {one.finding != null && <span>{write(one.finding)}</span>}
        </span>
      ))}
    </small>
  );
}
