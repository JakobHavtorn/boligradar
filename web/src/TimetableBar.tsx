import { DownloadBar } from "./DownloadBar";
import { formatDate } from "./format";
import { texts } from "./texts";
import { useTimetables } from "./roads";

/** Gets the timetables that travel times by public transport need, or newer ones. */
export function TimetableBar() {
  const file = useTimetables();
  const said = texts().downloads.timetables;
  return (
    <>
      <DownloadBar
        file={file}
        name={said.name}
        about={({ downloaded, first, last }) =>
          said.about(formatDate(downloaded), formatDate(first), formatDate(last))
        }
        blocked={file.state?.needs_roads ? said.blocked : null}
        starting={said.starting}
        finishing={said.finishing}
        missing={<p>{said.missing}</p>}
      />
      {file.state && (
        <small>
          {file.state.credit}.{" "}
          {file.state.installed && said.weekday(formatDate(file.state.installed.weekday))}
          {said.note}
        </small>
      )}
    </>
  );
}
