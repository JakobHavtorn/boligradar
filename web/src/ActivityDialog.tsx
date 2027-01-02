import { Dialog } from "./Dialog";
import type { Area } from "./collection";
import { formatMoment, formatNumber, sourceName } from "./format";
import { useDayOfReading, useModel } from "./model";
import { ReadMore } from "./ReadMore";
import { texts, write } from "./texts";
import { stopPath, useStop, useWork, type Job, type WorkItem } from "./work";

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
  const said = texts().windows.activity;
  const nameOf = ({ kind, code }: Area) => (kind === "postcode" ? code : (municipalities[code] ?? code));
  return (
    <Dialog onClose={onClose} aria-labelledby="activity-title" className="activity">
      <h2 id="activity-title">{said.title}</h2>
      {[error, stopError].map(
        (one, at) =>
          one && (
            <p role="alert" key={at}>
              {one.message}
            </p>
          ),
      )}
      {jobs?.length === 0 && <p>{said.none}</p>}
      {jobs?.map((job) => (
        <section key={job.kind} aria-labelledby={`activity-${job.kind}`}>
          <h3 id={`activity-${job.kind}`}>{said.jobs[job.kind]}</h3>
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
                        {item.street ?? said.aHome}
                      </button>
                    ) : (
                      item.street
                    ))}
                  {item.source && `${sourceName(item.source)}, `}
                  {item.area && nameOf(item.area)}
                  {job.kind === "questions" && home === null && said.aboutAll}
                  {describe(job.kind, item)}
                </span>
                {item.total > 0 && (
                  <progress value={item.done} max={item.total} aria-label={said.jobs[job.kind]} />
                )}
                {path && (
                  <button
                    disabled={isPending}
                    onClick={() => {
                      stop(path);
                    }}
                  >
                    {said.stop}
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
        <button className="primary">{texts().windows.close}</button>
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
  const said = texts().windows.activity;
  const [one, many] = said.waiting[kind as keyof typeof said.waiting] ?? ["waits", "wait"];
  return (
    <>
      {waiting > 0 && (
        <small>
          {formatNumber(waiting)} {waiting === 1 ? one : many}.
        </small>
      )}
      {reason && (
        <p className="reason">
          {write(reason).replace(/\.$/, "")}.{until && said.continues(formatMoment(until))}
        </p>
      )}
    </>
  );
}

const megabytes = (bytes: number) => formatNumber(Math.round(bytes / 1_000_000));

function describe(kind: Job["kind"], { done, total }: WorkItem): string {
  const said = texts().windows.activity;
  switch (kind) {
    case "collecting":
      return total > 0 ? said.pages(done, total) : said.looking;
    case "registers":
      return said.answers(formatNumber(done), formatNumber(total));
    case "documents":
      return said.pages(done, total);
    case "map":
    case "roads":
      return total > 0 ? said.megabytes(megabytes(done), megabytes(total)) : said.starting;
    case "plans":
      return said.oneFile;
    default:
      return "";
  }
}
