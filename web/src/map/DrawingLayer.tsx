import { useState, type PointerEvent } from "react";

import type { Point } from "./api";
import { simplify } from "./drawing";

/** How far, in pixels, the stored shape may be from the line of the hand. */
const TOLERANCE = 2;

interface Props {
  /** The corners in pixels, from the top left of the map. */
  onDrawn: (corners: Point[]) => void;
  /** The wheel still zooms the map below. */
  onWheel: (event: WheelEvent) => void;
}

/** Lies over the map, and follows one stroke of the mouse, a pen or a finger. */
export function DrawingLayer({ onDrawn, onWheel }: Props) {
  const [line, setLine] = useState<Point[]>([]);
  const at = (event: PointerEvent): Point => {
    const { left, top } = event.currentTarget.getBoundingClientRect();
    return [event.clientX - left, event.clientY - top];
  };
  return (
    <svg
      className="drawing-layer"
      aria-hidden="true"
      onPointerDown={(event) => {
        if (!event.isPrimary || event.button !== 0) return;
        event.currentTarget.setPointerCapture(event.pointerId);
        setLine([at(event)]);
      }}
      onPointerMove={(event) => {
        if (event.isPrimary && line.length > 0) setLine([...line, at(event)]);
      }}
      onPointerUp={(event) => {
        if (!event.isPrimary || line.length === 0) return;
        setLine([]);
        // A click is not a drawing.
        if (line.length > 2) onDrawn(simplify([...line, at(event)], TOLERANCE));
      }}
      onPointerCancel={() => {
        setLine([]);
      }}
      onWheel={(event) => {
        onWheel(event.nativeEvent);
      }}
    >
      <polygon points={line.map((point) => point.join(",")).join(" ")} />
    </svg>
  );
}
