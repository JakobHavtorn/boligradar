import "maplibre-gl/dist/maplibre-gl.css";
import {
  AttributionControl,
  Map as MapLibre,
  NavigationControl,
  setWorkerUrl,
  type GeoJSONSource,
  type MapLayerMouseEvent,
} from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { useEffect, useEffectEvent, useRef, useState } from "react";

import type { RouteLine } from "../api";
import type { ExpressionSpecification } from "maplibre-gl";
import { tileUrl, type OverlayId, type Shapes, type View } from "../overlays";
import type { Point, RegionBorders } from "./api";
import { DrawingLayer } from "./DrawingLayer";
import {
  boundsOf,
  drawPin,
  homeFeatures,
  regionFeatures,
  routeFeatures,
  spotFeatures,
  startBounds,
  type Placed,
  type Spot,
} from "./pins";
import { backgroundStyle, FONT } from "./style";
import { readColours, useTheme, type Theme } from "./theme";

setWorkerUrl(workerUrl);

const CLOSEST = 19;
// Finer than the user can zoom. So homes that share one point always form a group that can be opened.
const GROUPS_UNTIL = 24;
const NO_HOME = homeFeatures([]);
const NO_SPOTS: Spot[] = [];
const NO_ROUTES: RouteLine[] = [];
const FIT = { padding: 40, maxZoom: 15 };

/** What the map shows: the homes, or also one of the places, or everything with the ways. */
export type Fit = "homes" | "all" | { spot: string };

export interface CanvasProps {
  label: string;
  places: Placed[];
  regions: RegionBorders[];
  /** Places with a name that are not homes. */
  spots?: Spot[] | undefined;
  /** The ways of trips. */
  routes?: RouteLine[] | undefined;
  /** The place that stands out. */
  pointedSpot?: string | null;
  /** A change moves the map. With "homes" at the start, it opens at the homes and not at the regions. */
  fits?: Fit;
  /** The home that stands out. The map moves to it when it is out of sight. */
  chosen: number | null;
  /** Another home to mark, without moving the map. */
  pointed?: number | null;
  /** The map file, or `null` for a map without a background. */
  build: string | null;
  /** Under this name, the map keeps its position for the next time that it opens. */
  memory?: string;
  /** Who must be named beside the map. */
  credits: string[];
  /** The overlays on top of the homes, switched on by the user. */
  overlays?: OverlaysProps | undefined;
  /** On a page that scrolls, the wheel moves the page and not the map. */
  isInPage?: boolean;
  onChoose?: (home: number) => void;
  /** The user opened a group of homes that stand on the same spot. */
  onSameSpot?: (homes: number[]) => void;
  /** The pointer came to a place, or left it. */
  onPointSpot?: (spot: string | null) => void;
  /** The user clicked beside the homes. */
  onSpot?: (point: Point) => void;
  /** While this is here, the user draws and does not move the map. It gets the corners of the drawing. */
  onDrawn?: ((corners: Point[]) => void) | undefined;
}

/** The overlays of the map: which are on, what they show, and what they answer. */
export interface OverlaysProps {
  on: OverlayId[];
  shapes: Partial<Record<OverlayId, Shapes>>;
  /** The colour of each mark, from the legend that the server sends. */
  colours: Partial<Record<OverlayId, Record<string, string>>>;
  onShape?: (id: OverlayId, properties: Record<string, unknown>) => void;
  /** The map tells what it shows each time that the user stops moving it. */
  onView?: (view: View) => void;
}

interface Camera {
  center: [number, number];
  zoom: number;
}

const cameras = new Map<string, Camera>();

/** Draws the homes and the regions. It is a module of its own, because the map library is large. */
export default function MapCanvas(props: CanvasProps) {
  const theme = useTheme();
  // The library cannot change these on an open map, so they get a new one.
  return <Canvas key={`${theme} ${props.build} ${props.memory}`} theme={theme} {...props} />;
}

function Canvas({ theme, ...props }: CanvasProps & { theme: Theme }) {
  const { places, regions, spots = NO_SPOTS, routes = NO_ROUTES, chosen, pointed, label, onDrawn } = props;
  const marked = pointed ?? chosen;
  const box = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<MapLibre | null>(null);

  const choose = useEffectEvent((id: number) => props.onChoose?.(id));
  const sameSpot = useEffectEvent((ids: number[]) => props.onSameSpot?.(ids));
  const pointSpot = useEffectEvent((id: string | null) => props.onPointSpot?.(id));
  const spot = useEffectEvent((point: Point) => props.onSpot?.(point));
  const seen = useEffectEvent((made: MapLibre) => props.overlays?.onView?.(viewOf(made)));
  const shape = useEffectEvent((id: OverlayId, properties: Record<string, unknown>) =>
    props.overlays?.onShape?.(id, properties),
  );
  const showStart = useEffectEvent((made: MapLibre) => {
    made.fitBounds(boundsAtStart(props), { ...FIT, animate: false });
  });
  const open = useEffectEvent((container: HTMLDivElement) => {
    const made = openMap(container, props, theme);
    // Our own fit and a new size of the map are no choice of the user.
    let isMoved = props.memory !== undefined && cameras.has(props.memory);
    made.on("movestart", ({ originalEvent }) => {
      if (originalEvent) isMoved = true;
    });
    made.on("moveend", () => {
      if (!isMoved || !props.memory) return;
      const { lng, lat } = made.getCenter();
      cameras.set(props.memory, { center: [lng, lat], zoom: made.getZoom() });
    });
    made.on("resize", () => {
      if (!isMoved) showStart(made);
    });
    made.on("click", "homes", (event) => {
      const id: unknown = event.features?.[0]?.properties.id;
      if (typeof id === "number") choose(id);
    });
    made.on("click", "groups", (event) => void openGroup(made, event, sameSpot));
    if (props.onSpot) made.getCanvas().style.cursor = "crosshair";
    made.on("click", (event) => {
      const isHome = made.queryRenderedFeatures(event.point).some(({ source }) => source === "homes");
      if (!isHome) spot(toPoint(made, [event.point.x, event.point.y]));
    });
    for (const layer of ["homes", "groups"]) {
      made.on("mouseenter", layer, () => (made.getCanvas().style.cursor = "pointer"));
      made.on("mouseleave", layer, () => (made.getCanvas().style.cursor = ""));
    }
    made.on("mousemove", "spots", ({ features }) => {
      const id: unknown = features?.[0]?.properties.id;
      if (typeof id === "string") pointSpot(id);
    });
    made.on("mouseleave", "spots", () => {
      pointSpot(null);
    });
    made.on("moveend", () => seen(made));
    made.once("load", () => seen(made));
    for (const id of SHAPE_OVERLAYS) {
      made.on("click", `overlay-${id}`, (event) => {
        const found = event.features?.[0];
        if (found) shape(id, (found.properties ?? {}) as Record<string, unknown>);
      });
      made.on("mouseenter", `overlay-${id}`, () => (made.getCanvas().style.cursor = "pointer"));
      made.on("mouseleave", `overlay-${id}`, () => (made.getCanvas().style.cursor = ""));
    }
    return made;
  });

  useEffect(() => {
    if (!box.current) return;
    const made = open(box.current);
    let isOpen = true;
    // The pins have numbers, so the font must be there before the first one is drawn.
    void Promise.all([made.once("load"), document.fonts.load(`800 13px "${FONT}"`)]).then(() => {
      if (isOpen) setMap(made);
    });
    return () => {
      isOpen = false;
      setMap(null);
      made.remove();
    };
  }, []);

  useEffect(() => {
    if (map) addLayers(map);
  }, [map]);
  useEffect(() => {
    if (map) addOverlayLayers(map, props.overlays?.colours ?? {});
  }, [map]); // eslint-disable-line react-hooks/exhaustive-deps -- once per map
  const colours = props.overlays?.colours;
  useEffect(() => {
    if (!map) return;
    // The legend of each overlay says what its marks look like, and it can arrive after the map.
    for (const id of SHAPE_OVERLAYS) {
      if (map.getLayer(`overlay-${id}`))
        map.setPaintProperty(`overlay-${id}`, "fill-color", fillOf(MARK_OF[id], colours?.[id]));
    }
    if (map.getLayer("overlay-nature-lines"))
      map.setPaintProperty("overlay-nature-lines", "line-color", colours?.nature?.stream ?? "#4090d0");
  }, [map, colours]);
  const chosenOverlay = props.overlays?.on.join(" ") ?? "";
  useEffect(() => {
    if (!map) return;
    // Every overlay stands under the regions and the homes, and the drawn map hides while the
    // aerial photos show.
    const on = new Set(props.overlays?.on ?? []);
    for (const [id, layer] of OVERLAY_LAYERS)
      map.setLayoutProperty(layer, "visibility", on.has(id) ? "visible" : "none");
    const streets = !on.has("aerial");
    for (const layer of map.getStyle().layers) {
      if ((layer as { source?: string }).source === "background")
        map.setLayoutProperty(layer.id, "visibility", streets ? "visible" : "none");
    }
  }, [map, chosenOverlay]); // eslint-disable-line react-hooks/exhaustive-deps -- the choice as one word
  useEffect(() => {
    for (const [id, shapes] of Object.entries(props.overlays?.shapes ?? {})) {
      void map?.getSource<GeoJSONSource>(`overlay-${id}`)?.setData(shapes);
    }
  }, [map, props.overlays?.shapes]);
  useEffect(() => {
    void map?.getSource<GeoJSONSource>("regions")?.setData(regionFeatures(regions));
  }, [map, regions]);
  useEffect(() => {
    void map?.getSource<GeoJSONSource>("homes")?.setData(homeFeatures(places));
  }, [map, places]);
  useEffect(() => {
    void map?.getSource<GeoJSONSource>("spots")?.setData(spotFeatures(spots));
  }, [map, spots]);
  const pointedSpot = props.pointedSpot ?? null;
  useEffect(() => {
    map?.setFilter("pointed-spot", ["==", ["get", "id"], pointedSpot]);
  }, [map, pointedSpot]);
  useEffect(() => {
    void map?.getSource<GeoJSONSource>("routes")?.setData(routeFeatures(routes));
  }, [map, routes]);
  useEffect(() => {
    const home = places.find((place) => place.id === marked);
    void map?.getSource<GeoJSONSource>("chosen")?.setData(home ? homeFeatures([home]) : NO_HOME);
  }, [map, places, marked]);

  const fit = useEffectEvent((opened: MapLibre, what: Fit) => {
    const near = spots.filter(({ id }) => what === "all" || (typeof what === "object" && what.spot === id));
    const points = [...places, ...near].map(({ point }) => point);
    if (what === "all") points.push(...routes.flatMap((route) => route.points));
    const bounds = boundsOf(points);
    if (bounds) opened.fitBounds(bounds, FIT);
  });
  const { fits } = props;
  const lastFit = useRef(fits);
  useEffect(() => {
    if (!map || !fits || lastFit.current === fits) return;
    lastFit.current = fits;
    fit(map, fits);
  }, [map, fits]);

  const show = useEffectEvent((opened: MapLibre) => {
    const home = places.find((place) => place.id === chosen);
    if (home && !opened.getBounds().contains(home.point)) opened.easeTo({ center: home.point });
  });
  useEffect(() => {
    if (map) show(map);
  }, [map, chosen]);

  return (
    <>
      <div ref={box} className="map-canvas" role="region" aria-label={label} data-ready={map !== null} />
      {map && onDrawn && (
        <DrawingLayer
          onDrawn={(corners) => {
            onDrawn(corners.map((corner) => toPoint(map, corner)));
          }}
          onWheel={(event) => map.getCanvas().dispatchEvent(new WheelEvent(event.type, event))}
        />
      )}
    </>
  );
}

/** Five digits are about one metre. */
function toPoint(map: MapLibre, corner: Point): Point {
  const { lng, lat } = map.unproject(corner);
  return [Number(lng.toFixed(5)), Number(lat.toFixed(5))];
}

function boundsAtStart({ places, regions, spots = NO_SPOTS, fits }: CanvasProps) {
  return startBounds(fits === "homes" ? [] : regions, places.length > 0 ? places : spots);
}

function openMap(container: HTMLDivElement, props: CanvasProps, theme: Theme): MapLibre {
  const { build, credits, isInPage, memory } = props;
  const colours = readColours();
  const camera = memory === undefined ? undefined : cameras.get(memory);
  const map = new MapLibre({
    container,
    style: backgroundStyle(build, theme, colours),
    maxZoom: CLOSEST,
    dragRotate: false,
    pitchWithRotate: false,
    touchPitch: false,
    cooperativeGestures: isInPage ?? false,
    attributionControl: false,
    ...(camera ?? {
      bounds: boundsAtStart(props),
      fitBoundsOptions: FIT,
    }),
  });
  map.touchZoomRotate.disableRotation();
  map.keyboard.disableRotation();
  map.addControl(new NavigationControl({ showCompass: false }), "top-left");
  map.addControl(new AttributionControl({ compact: false, customAttribution: credits }), "bottom-left");
  map.setMissingStyleImageResolver((name) => {
    const isOurs = name.startsWith("pin ") || name.startsWith("group ");
    if (isOurs) map.addImage(name, drawPin(name, colours, 2), { pixelRatio: 2 });
  });
  return map;
}

function addLayers(map: MapLibre) {
  const { deep, signal, ink, land } = readColours();
  map.addSource("regions", { type: "geojson", data: regionFeatures([]) });
  map.addSource("homes", {
    type: "geojson",
    data: NO_HOME,
    cluster: true,
    clusterRadius: 28,
    clusterMaxZoom: GROUPS_UNTIL,
  });
  map.addSource("chosen", { type: "geojson", data: NO_HOME });
  map.addLayer({
    id: "region-area",
    type: "fill",
    source: "regions",
    paint: { "fill-color": deep, "fill-opacity": 0.05 },
  });
  map.addLayer({
    id: "region-border",
    type: "line",
    source: "regions",
    paint: { "line-color": signal, "line-width": 2, "line-dasharray": [3.5, 2.5] },
  });
  map.addSource("routes", { type: "geojson", data: routeFeatures([]) });
  map.addLayer({
    id: "routes",
    type: "line",
    source: "routes",
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": deep, "line-width": 3.5, "line-opacity": 0.75 },
  });
  map.addSource("spots", { type: "geojson", data: spotFeatures([]) });
  map.addLayer({
    id: "pointed-spot",
    type: "circle",
    source: "spots",
    filter: ["==", ["get", "id"], null],
    paint: { "circle-radius": 13, "circle-color": ink },
  });
  map.addLayer({
    id: "spots",
    type: "circle",
    source: "spots",
    paint: { "circle-radius": 6, "circle-color": ink, "circle-stroke-color": land, "circle-stroke-width": 2 },
  });
  map.addLayer({
    id: "spot-names",
    type: "symbol",
    source: "spots",
    layout: {
      "text-field": ["get", "name"],
      "text-font": [FONT],
      "text-size": 13,
      "text-offset": [0, 0.8],
      "text-anchor": "top",
      "text-optional": true,
    },
    paint: { "text-color": ink, "text-halo-color": land, "text-halo-width": 2 },
  });
  const always = { "icon-allow-overlap": true, "icon-ignore-placement": true } as const;
  map.addLayer({
    id: "homes",
    type: "symbol",
    source: "homes",
    filter: ["!", ["has", "point_count"]],
    layout: { "icon-image": ["get", "pin"], ...always },
  });
  map.addLayer({
    id: "groups",
    type: "symbol",
    source: "homes",
    filter: ["has", "point_count"],
    layout: { "icon-image": ["concat", "group ", ["get", "point_count"]], ...always },
  });
  map.addLayer({
    id: "chosen-ring",
    type: "circle",
    source: "chosen",
    paint: { "circle-radius": 19, "circle-color": ink },
  });
  map.addLayer({
    id: "chosen",
    type: "symbol",
    source: "chosen",
    layout: { "icon-image": ["get", "pin"], ...always },
  });
}

/** The overlays whose shapes the user can press. */
const SHAPE_OVERLAYS = ["soil", "flooding", "nature"] as const;

/** Each layer of the overlays, with the overlay that switches it. */
const OVERLAY_LAYERS: [OverlayId, string][] = [
  ["aerial", "overlay-aerial"],
  ["noise", "overlay-noise"],
  ["soil", "overlay-soil"],
  ["flooding", "overlay-flooding"],
  ["nature", "overlay-nature"],
  ["nature", "overlay-nature-lines"],
];

/** The property of the features of one overlay that names the mark of the legend. */
const MARK_OF: Record<(typeof SHAPE_OVERLAYS)[number], string> = {
  soil: "status",
  flooding: "kind",
  nature: "type",
};

/** Adds the overlays under the regions and the homes, each hidden until the user switches it on. */
function addOverlayLayers(map: MapLibre, colours: Partial<Record<OverlayId, Record<string, string>>>) {
  const under = "region-area";
  map.addSource("overlay-aerial", {
    type: "raster",
    tiles: [tileUrl("aerial")],
    tileSize: 256,
    attribution: "",
  });
  map.addLayer(
    { id: "overlay-aerial", type: "raster", source: "overlay-aerial", paint: { "raster-fade-duration": 0 } },
    under,
  );
  map.addSource("overlay-noise", {
    type: "raster",
    tiles: [tileUrl("noise")],
    tileSize: 256,
    maxzoom: 15, // The noise map has no finer pictures; the map itself makes them larger.
    attribution: "",
  });
  map.addLayer(
    {
      id: "overlay-noise",
      type: "raster",
      source: "overlay-noise",
      paint: { "raster-opacity": 0.6, "raster-fade-duration": 0 },
    },
    under,
  );
  for (const id of SHAPE_OVERLAYS) {
    map.addSource(`overlay-${id}`, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer(
      {
        id: `overlay-${id}`,
        type: "fill",
        source: `overlay-${id}`,
        paint: {
          "fill-color": fillOf(MARK_OF[id], colours[id]) as ExpressionSpecification,
          "fill-opacity": 0.35,
        },
      },
      under,
    );
  }
  // The streams of the protected nature are lines, which a fill cannot draw.
  map.addLayer(
    {
      id: "overlay-nature-lines",
      type: "line",
      source: "overlay-nature",
      filter: ["==", ["geometry-type"], "LineString"],
      paint: { "line-color": colours.nature?.stream ?? "#4090d0", "line-width": 2, "line-opacity": 0.8 },
    },
    under,
  );
}

/** The colour of each mark, as MapLibre compares it. Without a legend there is one grey. */
function fillOf(
  property: string,
  colours: Record<string, string> | undefined,
): string | ExpressionSpecification {
  const pairs = Object.entries(colours ?? {}).flatMap(([mark, colour]) => [mark, colour]);
  if (pairs.length === 0) return "#808080"; // MapLibre refuses a comparison without anything to compare.
  return ["match", ["get", property], ...pairs, "#808080"] as unknown as ExpressionSpecification;
}

/** What the map shows: the part of it that the user sees, and how near it is. */
function viewOf(map: MapLibre): View {
  const bounds = map.getBounds();
  return {
    zoom: map.getZoom(),
    west: bounds.getWest(),
    south: bounds.getSouth(),
    east: bounds.getEast(),
    north: bounds.getNorth(),
  };
}

/** Zooms in until the group falls apart. When it never does, the homes stand on the same spot. */
async function openGroup(map: MapLibre, event: MapLayerMouseEvent, onSameSpot: (homes: number[]) => void) {
  const group = event.features?.[0];
  const source = map.getSource<GeoJSONSource>("homes");
  if (!group || !source || group.geometry.type !== "Point") return;
  const id = Number(group.properties.cluster_id);
  const zoom = await source.getClusterExpansionZoom(id);
  if (zoom <= CLOSEST) {
    const { originalEvent } = event; // It says that the user moved the map.
    map.easeTo({ center: group.geometry.coordinates as [number, number], zoom }, { originalEvent });
    return;
  }
  const homes = await source.getClusterLeaves(id, Infinity, 0);
  onSameSpot(homes.map((home) => Number(home.properties?.id)));
}
