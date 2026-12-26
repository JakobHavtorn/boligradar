import { useRef, type PointerEvent } from "react";

import type { Distribution } from "../api";

export interface Handle {
  /** `null` puts the handle at `restsAt`. */
  value: number | null;
  restsAt?: "low" | "high";
  at: "top" | "bottom";
  hollow?: boolean;
  onMove: (value: number | null) => void;
}

interface Props {
  /** The homes over the range. Without it, the chart is a plain line. */
  counts?: number[];
  low: number;
  high: number;
  step: number;
  handles: Handle[];
  /** How strongly to colour the homes at a value, from 0 to 1. */
  strength?: (value: number) => number;
  /** A line over the chart, as points of value and height from 0 to 1. */
  line?: [value: number, height: number][];
}

/**
 * Bars for the homes, and handles that the user drags.
 * Screen readers and the Tab key skip it, because each handle has a number field.
 */
export function Chart({ counts, low, high, step, handles, strength, line }: Props) {
  const area = useRef<HTMLDivElement>(null);
  const span = high - low || 1;
  const share = (value: number) => Math.min(1, Math.max(0, (value - low) / span));
  const shareOf = (handle: Handle) =>
    handle.value === null ? (handle.restsAt === "low" ? 0 : 1) : share(handle.value);
  const most = Math.max(1, ...(counts ?? []));

  const move = (handle: Handle, event: PointerEvent) => {
    const box = area.current?.getBoundingClientRect();
    if (!box?.width) return;
    const at = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
    const isAtRest = handle.restsAt !== undefined && at === (handle.restsAt === "low" ? 0 : 1);
    const value = isAtRest ? null : Number((Math.round((low + at * span) / step) * step).toFixed(6));
    if (value !== handle.value) handle.onMove(value);
  };
  return (
    <div className={counts ? "chart" : "chart plain"} ref={area} aria-hidden="true">
      <div className="bars">
        {counts?.map((count, index) => {
          const middle = low + ((index + 0.5) / counts.length) * span;
          const inside = Math.round((strength?.(middle) ?? 1) * 100);
          return (
            <i
              key={index}
              style={{
                height: count ? `${Math.max(8, (count / most) * 100)}%` : 0,
                background: `color-mix(in srgb, var(--deep) ${inside}%, var(--line))`,
              }}
            />
          );
        })}
      </div>
      {line && (
        <svg viewBox="0 0 100 100" preserveAspectRatio="none">
          <polyline
            points={line.map(([value, height]) => `${share(value) * 100},${100 - height * 100}`).join(" ")}
          />
        </svg>
      )}
      {handles.map((handle, index) => (
        <span
          key={index}
          className={`handle ${handle.at}${handle.hollow ? " hollow" : ""}`}
          style={{ left: `${shareOf(handle) * 100}%` }}
          onPointerDown={(event) => {
            event.preventDefault();
            event.currentTarget.setPointerCapture(event.pointerId);
          }}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) move(handle, event);
          }}
        />
      ))}
    </div>
  );
}

/** The range and bars for a field, before the first answer arrives too. */
export const chartRange = (field: { low: number; high: number }, distribution: Distribution | undefined) => ({
  counts: distribution?.counts ?? [],
  low: distribution?.low ?? field.low,
  high: distribution?.high ?? field.high,
});
