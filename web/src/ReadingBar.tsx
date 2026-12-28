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
  const { state, tryAgain } = useAutoReading(id, model?.is_on === true, isOn);
  if (!model?.is_on || !state) return null;
  const { waiting, read_today: read, limit, problem, until, is_reading: isReading } = state;
  const isFull = read >= limit;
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
        {waiting === 0 ? "All are read" : `${waiting} ${waiting === 1 ? "home waits" : "homes wait"}`}
        {`, ${read} read today, at most ${limit} a day`}
        {isOn && isFull && waiting > 0 && ". It goes on tomorrow"}
        {isOn && !isFull && !problem && isReading && ". It reads now"}
      </small>
      {isOn && problem && (
        <small role="alert">
          {problem} {until && `It goes on ${formatMoment(until)}.`}{" "}
          <button
            className="link"
            onClick={() => {
              tryAgain();
            }}
          >
            Try now
          </button>
        </small>
      )}
    </div>
  );
}
