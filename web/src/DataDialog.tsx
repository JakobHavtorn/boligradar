import { Sheet } from "./Dialog";
import { texts } from "./texts";
import { MapFileBar } from "./map/MapFileBar";
import { useMapFile } from "./map/api";
import { RoadBar } from "./RoadBar";
import { TimetableBar } from "./TimetableBar";

/** The files that Boligradar downloads to this computer, with their dates. */
export function DataDialog({ onClose }: { onClose: () => void }) {
  const map = useMapFile();
  const said = texts().windows.data;
  return (
    <Sheet title={said.title} intro={said.text} className="data" onClose={onClose}>
      <section aria-label={said.map}>
        <h3>{said.map}</h3>
        <MapFileBar file={map} />
        {/* Only this window names the source of the map. On the map, its attribution control does. */}
        {map.state && <small>{texts().downloads.map.source}</small>}
      </section>
      <section aria-label={said.roads}>
        <h3>{said.roads}</h3>
        <RoadBar />
      </section>
      <section aria-label={said.timetablesShort}>
        <h3>{said.timetables}</h3>
        <TimetableBar />
      </section>
    </Sheet>
  );
}
