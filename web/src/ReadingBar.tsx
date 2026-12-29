import type { Search } from "./api";
import { formatMoment } from "./format";
import { useAutoReading, useModel } from "./model";

interface Props {
  id: number;
  search: Search;
  onChange: (search: Search) => void;
}

/** Lets a model read the homes of a search without a press, and says how far it is. */
export function ReadingBar({ id, search, onChange }: Props) {
  const { data: model } = useModel();
  const isOn = search.reads_texts;
  const { state, tryAgain, allowMore, isAllowing } = useAutoReading(id, model?.is_on === true, isOn);
  if (!model?.is_on || !state) return null;
  const {
    waiting,
    skipped,
    read_today: read,
    limit,
    per_day: perDay,
    problem,
    until,
    is_reading: isReading,
  } = state;
  const isFull = read >= limit;
  const again = (
    <button
      className="link"
      onClick={() => {
        tryAgain();
      }}
    >
      Try now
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
        The model reads the texts of these homes by itself
      </label>
      <small role="status">
        {waiting > 0
          ? `${waiting} ${waiting === 1 ? "home waits" : "homes wait"}`
          : skipped > 0
            ? "No home waits"
            : "All are read"}
        {`, ${read} read today, at most ${limit} today`}
        {isOn && isFull && waiting > 0 && ". It goes on tomorrow"}
        {isOn && !isFull && !problem && isReading && ". It reads now"}
      </small>
      {isOn && isFull && waiting > 0 && perDay > 0 && (
        <button
          disabled={isAllowing}
          onClick={() => {
            allowMore();
          }}
        >
          Read {perDay} more today
        </button>
      )}
      {isOn && problem && (
        <small role="alert">
          {problem} {until && `It goes on ${formatMoment(until)}.`} {!skipped && again}
        </small>
      )}
      {isOn && skipped > 0 && (
        <small>
          {skipped === 1 ? "1 home is not read" : `${skipped} homes are not read`}, because it failed or you
          stopped it. {again}
        </small>
      )}
    </div>
  );
}
