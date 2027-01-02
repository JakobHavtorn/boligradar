import type { Search } from "./api";
import { formatMoment } from "./format";
import { useAutoReading, useModel } from "./model";
import { ReadMore } from "./ReadMore";
import { texts, write } from "./texts";

interface Props {
  id: number;
  search: Search;
}

/** Says how far the model is with reading the homes of a search. The setting stands in the editor. */
export function ReadingBar({ id, search }: Props) {
  const { data: model } = useModel();
  const isOn = search.reads_texts;
  const { state, tryAgain } = useAutoReading(id, model?.is_on === true, isOn);
  if (!model?.is_on || !state) return null;
  const { waiting, skipped, read_today: read, limit, problem, until, is_reading: isReading } = state;
  const isFull = read >= limit;
  const said = texts().list.reading;
  const again = (
    <button
      className="link"
      onClick={() => {
        tryAgain();
      }}
    >
      {said.tryNow}
    </button>
  );
  return (
    <div className="row reading-bar">
      <small role="status">
        {waiting > 0 ? said.waits(waiting) : skipped > 0 ? said.noneWaits : said.allRead}
        {`, ${said.today(read, limit)}`}
        {isOn && isFull && waiting > 0 && said.tomorrow}
        {isOn && !isFull && !problem && isReading && said.now}
      </small>
      {isOn && <ReadMore day={state} />}
      {isOn && problem && (
        <small role="alert">
          {write(problem)} {until && said.continues(formatMoment(until))} {!skipped && again}
        </small>
      )}
      {isOn && skipped > 0 && (
        <small>
          {said.notRead(skipped)}
          {again}
        </small>
      )}
    </div>
  );
}
