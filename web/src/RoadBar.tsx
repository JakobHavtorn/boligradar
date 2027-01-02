import { DownloadBar } from "./DownloadBar";
import { formatDate, formatSize } from "./format";
import { texts } from "./texts";
import { useRoads } from "./roads";

/** Gets the roads that travel times need, or newer ones. */
export function RoadBar() {
  const file = useRoads();
  const said = texts().downloads.roads;
  return (
    <>
      <DownloadBar
        file={file}
        name={said.name}
        about={({ day }) => said.about(formatDate(day))}
        starting={said.starting}
        finishing={said.finishing}
        missing={<p>{said.missing}</p>}
      />
      {file.state && (
        <small>
          {file.state.credit}.{" "}
          {file.state.installed && said.uses(formatSize(file.state.installed.size))}
          {said.queues}
        </small>
      )}
    </>
  );
}
