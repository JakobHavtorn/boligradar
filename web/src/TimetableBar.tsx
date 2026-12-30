import { DownloadBar } from "./DownloadBar";
import { formatDate } from "./format";
import { useTimetables } from "./roads";

/** Gets the timetables that travel times by public transport need, or newer ones. */
export function TimetableBar() {
  const file = useTimetables();
  return (
    <>
      <DownloadBar
        file={file}
        name="timetables"
        about={({ downloaded, first, last }) =>
          `Downloaded ${formatDate(downloaded)}. They cover ${formatDate(first)} to ${formatDate(last)}.`
        }
        blocked={file.state?.needs_roads ? "Download the roads first." : null}
        starting="Asks Rejseplanen for the timetables"
        finishing="Builds the network again with them, about 15 minutes"
        missing={
          <p>
            Travel times by public transport need the timetables of Rejseplanen on this computer. The download
            is about 50 MB. Then the road network is built again with them, which takes about 15 minutes and
            up to 4 GB of memory.
          </p>
        }
      />
      {file.state && (
        <small>
          {file.state.credit}.{" "}
          {file.state.installed &&
            `Travel times use the departures of ${formatDate(file.state.installed.weekday)}, a normal weekday. `}
          There are no delays in them. Rejseplanen makes new timetables now and then.
        </small>
      )}
    </>
  );
}
