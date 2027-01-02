import { useQuery } from "@tanstack/react-query";
import { type View } from "../overlays";

import { texts } from "../texts";
import {
  askTile,
  centreTile,
  OVERLAY_IDS,
  shapeTiles,
  shapesOf,
  type Overlay,
  type OverlayId,
  type Shapes,
} from "../overlays";

const SHOWN_FROM = 12; // a zoom at which the map shows the streets
const MINUTE = 60_000;

/** How the page keeps the choice of the user: in the browser, so that the map remembers it. */
const CHOICE = "boligradar:overlays";

export function readChoice(): OverlayId[] {
  try {
    const stored = JSON.parse(window.localStorage.getItem(CHOICE) ?? "[]") as unknown;
    return Array.isArray(stored) ? OVERLAY_IDS.filter((id) => stored.includes(id)) : [];
  } catch {
    return [];
  }
}

export function writeChoice(on: OverlayId[]): void {
  window.localStorage.setItem(CHOICE, JSON.stringify(on));
}

/** What the map says about each overlay that is on: its shapes, and why one cannot load. */
export interface OverlayState {
  shapes: Partial<Record<OverlayId, Shapes>>;
  problems: Partial<Record<OverlayId, string>>;
  /** The overlays that are still arriving, and the ones that the view does not show. */
  isBusy: (id: OverlayId) => boolean;
}

/** Fetches what the overlays of the map need for the view, from the server that keeps a copy. */
export function useOverlayState(overlays: Overlay[], on: OverlayId[], view: View | null): OverlayState {
  const wanted = overlays.filter((one) => on.includes(one.id));
  const streets = view !== null && view.zoom >= SHOWN_FROM;
  const shapeOverlays = wanted.filter((one) => one.kind === "shapes" && streets);
  const pictureOverlays = wanted.filter((one) => one.kind === "tiles");
  const tiles = view ? centreTile(view) : null;

  const shapes = useQuery({
    // One question for all overlays together: they follow the same view.
    queryKey: ["overlay-shapes", shapeOverlays.map((one) => one.id), view],
    enabled: shapeOverlays.length > 0 && view !== null,
    staleTime: MINUTE,
    queryFn: async () => {
      if (view === null) return { shapes: {}, problems: {} };
      const answers = await Promise.all(
        shapeOverlays.map(async (overlay) => {
          try {
            return [overlay.id, await shapesOf(overlay, shapeTiles(overlay, view))] as const;
          } catch (error) {
            return [overlay.id, { problem: messageOf(error) }] as const;
          }
        }),
      );
      return {
        shapes: Object.fromEntries(answers.filter(([, one]) => "features" in one)) as Partial<
          Record<OverlayId, Shapes>
        >,
        problems: Object.fromEntries(
          answers
            .filter(([, one]) => "problem" in one)
            .map(([id, one]) => [id, (one as { problem: string }).problem]),
        ) as Partial<Record<OverlayId, string>>,
      };
    },
  });

  const tilesProbe = useQuery({
    // The tile of the middle stands for the tiles that the user sees.
    queryKey: ["overlay-tiles", pictureOverlays.map((one) => one.id), tiles],
    enabled: pictureOverlays.length > 0 && tiles !== null,
    staleTime: MINUTE,
    retry: false,
    queryFn: async () => {
      if (tiles === null) return {};
      const answers = await Promise.all(
        pictureOverlays.map(async (overlay) => {
          return [overlay.id, await askTile(overlay.id, tiles)] as const;
        }),
      );
      return Object.fromEntries(answers) as Partial<Record<OverlayId, string | null>>;
    },
  });

  const problems = { ...shapes.data?.problems };
  for (const [id, problem] of Object.entries(tilesProbe.data ?? {})) {
    if (problem) problems[id as OverlayId] = problem;
  }
  const busy = new Set([
    ...(shapes.isFetching ? shapeOverlays.map((one) => one.id) : []),
    ...(tilesProbe.isFetching ? pictureOverlays.map((one) => one.id) : []),
  ]);
  return {
    shapes: shapes.data?.shapes ?? {},
    problems,
    isBusy: (id: OverlayId) => busy.has(id),
  };
}

function messageOf(error: unknown): string {
  return error instanceof Error ? error.message : "The service did not answer.";
}

interface Props {
  overlays: Overlay[];
  on: OverlayId[];
  onChoice: (on: OverlayId[]) => void;
  state: OverlayState;
  view: View | null;
}

/** The switches of the overlays of the map, each with its source, its date and its legend. */
export function OverlayPanel({ overlays, on, onChoice, state, view }: Props) {
  const t = texts().overlays;
  return (
    <section className="overlay-panel" aria-label={t.title}>
      <details>
        <summary>{t.title}</summary>
        <p>{t.hint}</p>
        {overlays.map((overlay) => (
          <OneOverlay
            key={overlay.id}
            overlay={overlay}
            isOn={on.includes(overlay.id)}
            problem={state.problems[overlay.id]}
            isBusy={state.isBusy(overlay.id)}
            showsShapes={view !== null && view.zoom >= SHOWN_FROM}
            onSwitch={() => {
              onChoice(on.includes(overlay.id) ? on.filter((id) => id !== overlay.id) : [...on, overlay.id]);
            }}
          />
        ))}
      </details>
    </section>
  );
}

function OneOverlay({
  overlay,
  isOn,
  problem,
  isBusy,
  showsShapes,
  onSwitch,
}: {
  overlay: Overlay;
  isOn: boolean;
  problem: string | undefined;
  isBusy: boolean;
  showsShapes: boolean;
  onSwitch: () => void;
}) {
  const t = texts().overlays;
  return (
    <div className="overlay-row">
      <label>
        <input
          type="checkbox"
          checked={isOn}
          onChange={() => {
            onSwitch();
          }}
        />{" "}
        {t.names[overlay.id]}
      </label>
      <small>
        {overlay.credit} · {t.date(overlay.date)}
      </small>
      <small>{t.hints[overlay.id]}</small>
      {isOn && problem !== undefined && (
        <p className="overlay-problem" role="status">
          {t.states.cannotLoad(problem)}
        </p>
      )}
      {isOn && problem === undefined && isBusy && <p role="status">{t.states.loading}</p>}
      {isOn && problem === undefined && overlay.kind === "shapes" && !showsShapes && (
        <p role="status">{t.states.zoomIn}</p>
      )}
      {isOn && overlay.legend.length > 0 && (
        <ul className="overlay-legend">
          {overlay.legend.map((one) => (
            <li key={one.key}>
              <i style={{ background: one.colour }} aria-hidden="true" /> {labelOf(overlay.id, one.key)}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** The name of one mark, which the keys of the server stand for. */
function labelOf(id: OverlayId, key: string): string {
  const t = texts().overlays;
  if (id === "noise") return key === "75" ? t.noiseTop : t.noiseStep(Number(key));
  return t.marks[key as keyof typeof t.marks] ?? key;
}
