import { useLayoutEffect, useState } from "react";

import { texts } from "./texts";

interface Props {
  /** Names the custom property with the width, and the place where the browser keeps it. */
  name: "sidebar" | "homes" | "chat" | "column";
  label: string;
  /** The id of the part that gets wider. */
  of: string;
  /** The side of that part where this edge stands. */
  side: "left" | "right";
  least: number;
  normal: number;
  most: number;
}

const STEP = 16; // pixels for one press of an arrow key

/** An edge to drag, for the width of a part of the page. The styles keep room for the other parts. */
export function Edge({ name, label, of, side, least, normal, most }: Props) {
  const key = `boligradar:width-${name}`;
  const [width, setWidth] = useState(() => Number(localStorage.getItem(key)) || normal);
  const [isDragging, setIsDragging] = useState(false);
  const box = () => document.getElementById(of)?.getBoundingClientRect();
  /** What the part has now. A narrow window can give it less than the asked width. */
  const shown = () => box()?.width || width;
  const change = (next: number) => {
    setWidth(Math.round(Math.min(most, Math.max(least, next))));
  };
  useLayoutEffect(() => {
    localStorage.setItem(key, String(width));
    document.documentElement.style.setProperty(`--${name}-width`, `${width}px`);
  }, [key, name, width]);
  return (
    // A separator that takes the focus is a control: https://www.w3.org/WAI/ARIA/apg/patterns/windowsplitter/
    // eslint-disable-next-line jsx-a11y/no-noninteractive-element-interactions
    <div
      className={`edge ${side}${isDragging ? " dragging" : ""}`}
      role="separator"
      // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex
      tabIndex={0}
      aria-orientation="vertical"
      aria-label={label}
      aria-controls={of}
      aria-valuenow={width}
      aria-valuemin={least}
      aria-valuemax={most}
      title={texts().common.widthHelp}
      onPointerDown={(event) => {
        event.preventDefault();
        event.currentTarget.setPointerCapture(event.pointerId);
        setIsDragging(true);
      }}
      onPointerMove={({ clientX }) => {
        const now = box();
        if (isDragging && now) change(side === "right" ? clientX - now.left : now.right - clientX);
      }}
      onLostPointerCapture={() => {
        setIsDragging(false);
        change(shown()); // So that the next change starts at what is there.
      }}
      onDoubleClick={() => {
        change(normal);
      }}
      onKeyDown={(event) => {
        const step = { ArrowLeft: -STEP, ArrowRight: STEP }[event.key];
        if (!step || event.altKey) return;
        event.preventDefault();
        event.stopPropagation(); // On the page of a home, the arrows go to another home.
        change(shown() + (side === "right" ? step : -step));
      }}
    />
  );
}
