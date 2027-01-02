import { useMoreReadings, type DayOfReading } from "./model";
import { texts } from "./texts";

/** Lets the model read more homes today, once it has reached the limit and homes still wait. */
export function ReadMore({
  day,
}: {
  day: Pick<DayOfReading, "waiting" | "read_today" | "limit" | "per_day">;
}) {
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
        {texts().list.reading.moreToday(perDay)}
      </button>
      {error && <small role="alert">{error.message}</small>}
    </>
  );
}
