# Map and travel

The map runs from a file on your own computer, and so do the routes behind your travel times.

## Map

The map of Denmark is one file of about 625 MB on your own computer. Press "Download the map" on the page, or run:

```bash
uv run boligradar download map
```

The page gets the streets from that file, so the map works offline and does not depend on a map service. The file comes from [Protomaps](https://protomaps.com), with data from OpenStreetMap. Download it again when you want newer streets.

Without the file, the homes and the regions still show, on an empty background.

To draw a region, press "Draw a region" or the key `d`. Then draw around the area with the mouse or a finger. Homes inside the line count.

## Overlays

Over the map you can switch on the overlays of the authorities: noise, soil contamination, flooding, protected nature and aerial photos. Boligradar fetches each from an open service and keeps a copy on this computer, so an area that you have seen works offline. The service sees which area you look at. A legend in the corner of the map names the marks. The aerial photos need the free key of Dataforsyningen: see [the keys](registers.md#the-keys).

## Travel times

Travel times are calculated on your own computer too. Press "Download the road network" in a search, or run:

```bash
uv run boligradar download roads
```

This gets the roads of Denmark, about 500 MB, and builds a network in less than a minute. The network keeps the file of the roads, so it uses about 1.1 GB. The roads come from [Geofabrik](https://download.geofabrik.de), with data from OpenStreetMap. No place of yours leaves the computer.

Trips by public transport need the timetables too. Press "Data" in the sidebar, then "Download the timetables", or run:

```bash
uv run boligradar download timetables
```

This gets the timetables of all of Denmark from [Rejseplanen](https://www.rejseplanen.dk), about 50 MB and with no key, and builds the network again with them. That takes about 15 minutes and up to 4 GB of memory, and the network then uses about 1.25 GB. The timetables cover about three months, and have no delays. Download newer ones now and then: the page shows the day of the last download.
