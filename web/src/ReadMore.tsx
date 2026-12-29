import { useMoreReadings, type DayOfReading } from "./model";

/** Lets the model read more homes today, once it has reached the limit and homes still wait. */
export function ReadMore({ day }: { day: DayOfReading }) {
  const { mutate, isPending, error } = useMoreReadings();
  const { waiting, read_today: read, limit, per_day: perDay } = day;
  if (read < limit || waiting === 0 || perDay === 0) return null;
  return (
    <>
      <button
        disabled={isPending}
        onClick={() => {
          mutate();
        }}
      >
        Read {perDay} more today
      </button>
      {error && <small role="alert">{error.message}</small>}
    </>
  );
}
