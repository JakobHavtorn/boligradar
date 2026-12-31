import { Dialog } from "./Dialog";
import type { Area } from "./collection";
import { formatMoment, formatNumber, sourceName } from "./format";
import { useDayOfReading, useModel } from "./model";
import { ReadMore } from "./ReadMore";
import { stopPath, useStop, useWork, type Job, type WorkItem } from "./work";

const TITLES: Record<Job["kind"], string> = {
  collecting: "Collecting homes",
  registers: "Asking the registers about homes",
  plans: "Fetching local plans",
  homes: "Reading listings with the model",
  documents: "Reading documents with the model",
  questions: "Answering questions",
  map: "Downloading the map",
  roads: "Downloading the roads",
};
const WAITING: Partial<Record<Job["kind"], [one: string, many: string]>> = {
  collecting: ["region waits", "regions wait"],
  plans: ["file waits", "files wait"],
  homes: ["home waits", "homes wait"],
  documents: ["document waits", "documents wait"],
};

interface Props {
  municipalities: Record<string, string>;
  /** Opens the page of a home. Without a search there is none. */
  onOpen?: ((home: number) => void) | undefined;
  onClose: () => void;
}

/** All that the tool fetches, asks and reads now, and what waits. */
export function ActivityDialog({ municipalities, onOpen, onClose }: Props) {
  const { data: jobs, error } = useWork({ isOpen: true });
  const { mutate: stop, isPending, error: stopError } = useStop();
  const nameOf = ({ kind, code }: Area) => (kind === "postcode" ? code : (municipalities[code] ?? code));
  return (
    <Dialog onClose={onClose} aria-labelledby="activity-title" className="activity">
      <h2 id="activity-title">Activity</h2>
      {[error, stopError].map(
        (one, at) =>
          one && (
            <p role="alert" key={at}>
              {one.message}
            </p>
          ),
      )}
      {jobs?.length === 0 && <p>Nothing runs, and nothing waits.</p>}
      {jobs?.map((job) => (
        <section key={job.kind} aria-labelledby={`activity-${job.kind}`}>
          <h3 id={`activity-${job.kind}`}>{TITLES[job.kind]}</h3>
          {job.items.map((item, at) => {
            const path = stopPath(job, item);
            const { home } = item;
            return (
              <div className="row" key={at}>
                <span>
                  {item.name && `${item.name}, `}
                  {home !== null &&
                    (onOpen ? (
                      <button
                        className="link"
                        onClick={() => {
                          onOpen(home);
                        }}
                      >
                        {item.street ?? "a home"}
                      </button>
                    ) : (
                      item.street
                    ))}
                  {item.source && `${sourceName(item.source)}, `}
                  {item.area && nameOf(item.area)}
                  {job.kind === "questions" && home === null && "About all homes of a search"}
                  {describe(job.kind, item)}
                </span>
                {item.total > 0 && (
                  <progress value={item.done} max={item.total} aria-label={TITLES[job.kind]} />
                )}
                {path && (
                  <button
                    disabled={isPending}
                    onClick={() => {
                      stop(path);
                    }}
                  >
                    Stop
                  </button>
                )}
              </div>
            );
          })}
          <Waits job={job} />
          {job.kind === "homes" && <MoreToday />}
        </section>
      ))}
      <form method="dialog">
        <button className="primary">Close</button>
      </form>
    </Dialog>
  );
}

/** Lets the model read more homes today, when the limit of today stops it. */
function MoreToday() {
  const { data: model } = useModel();
  const { data: day } = useDayOfReading(model?.is_on === true);
  return day ? <ReadMore day={day} /> : null;
}

function Waits({ job: { kind, waiting, reason, until } }: { job: Job }) {
  const [one, many] = WAITING[kind] ?? ["waits", "wait"];
  return (
    <>
      {waiting > 0 && (
        <small>
          {formatNumber(waiting)} {waiting === 1 ? one : many}.
        </small>
      )}
      {reason && (
        <p className="reason">
          {reason.replace(/\.$/, "")}.{until && ` It continues after ${formatMoment(until)}.`}
        </p>
      )}
    </>
  );
}

const megabytes = (bytes: number) => formatNumber(Math.round(bytes / 1_000_000));

function describe(kind: Job["kind"], { done, total }: WorkItem): string {
  switch (kind) {
    case "collecting":
      return total > 0 ? `: ${done} of ${total} pages` : ": looking for homes";
    case "registers":
      return `${formatNumber(done)} of ${formatNumber(total)} answers`;
    case "documents":
      return `: ${done} of ${total} pages`;
    case "map":
    case "roads":
      return total > 0 ? `${megabytes(done)} of ${megabytes(total)} MB` : "Starting";
    case "plans":
      return "One file now";
    default:
      return "";
  }
}
