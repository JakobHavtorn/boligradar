import { Dialog } from "./Dialog";
import { MapFileBar } from "./map/MapFileBar";
import { useMapFile } from "./map/api";
import { RoadBar } from "./RoadBar";
import { TimetableBar } from "./TimetableBar";

/** The files that Boligradar downloads to this computer, with their dates. */
export function DataDialog({ onClose }: { onClose: () => void }) {
  const map = useMapFile();
  return (
    <Dialog onClose={onClose} aria-labelledby="data-title" className="data">
      <h2 id="data-title">Data</h2>
      <p>
        Boligradar keeps these files on this computer, so that it works without the internet. Each one gets
        newer only when you download it again.
      </p>
      <section aria-label="Map">
        <h3>Map</h3>
        <MapFileBar file={map} />
      </section>
      <section aria-label="Roads">
        <h3>Roads</h3>
        <RoadBar />
      </section>
      <section aria-label="Timetables">
        <h3>Timetables of public transport</h3>
        <TimetableBar />
      </section>
      <form method="dialog">
        <button className="primary">Close</button>
      </form>
    </Dialog>
  );
}
