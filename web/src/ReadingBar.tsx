import type { Search } from "./api";
import { formatMoment } from "./format";
import { useAutoReading, useModel } from "./model";
import { ReadMore } from "./ReadMore";
import { texts } from "./texts";

interface Props {
  id: number;
  search: Search;
  onChange: (search: Search) => void;
}

/** Lets a model read the homes of a search without a press, and says how far it is. */
export function ReadingBar({ id, search, onChange }: Props) {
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
      <label>
        <input
          type="checkbox"
          checked={isOn}
          onChange={() => {
            onChange({ ...search, reads_texts: !isOn });
          }}
        />{" "}
        {said.auto}
      </label>
      <small role="status">
        {waiting > 0
          ? said.waits(waiting)
          : skipped > 0
            ? said.noneWaits
            : said.allRead}
        {`, ${said.today(read, limit)}`}
        {isOn && isFull && waiting > 0 && said.tomorrow}
        {isOn && !isFull && !problem && isReading && said.now}
      </small>
      {isOn && <ReadMore day={state} />}
      {isOn && problem && (
        <small role="alert">
          {problem} {until && said.continues(formatMoment(until))} {!skipped && again}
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
