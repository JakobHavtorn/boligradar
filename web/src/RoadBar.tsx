import { DownloadBar } from "./DownloadBar";
import { formatDate, formatSize } from "./format";
import { useRoads } from "./roads";

/** Gets the roads that travel times need, or newer ones. */
export function RoadBar() {
  const file = useRoads();
  return (
    <>
      <DownloadBar
        file={file}
        name="road network"
        about={({ day }) => `Road network of ${formatDate(day)}`}
        starting="Asks for the roads"
        finishing="Builds the network, less than a minute"
        missing={
          <p>
            Travel times and distances need the roads of Denmark on this computer. The download is about 500
            MB, and then uses about 560 MB. After that, no travel time needs the internet.
          </p>
        }
      />
      {file.state && (
        <small>
          {file.state.credit}.{" "}
          {file.state.installed && `The network uses ${formatSize(file.state.installed.size)} on the disk. `}
          Times by car are without queues.
        </small>
      )}
    </>
  );
}
