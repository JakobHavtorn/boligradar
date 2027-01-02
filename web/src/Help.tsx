import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

import { texts } from "./texts";

const MARGIN = 8;

/** Moves a box to the left, as far as it would stand outside the window. */
export function keepInside(box: HTMLElement | null) {
  if (!box) return;
  box.style.translate = "0";
  const over = box.getBoundingClientRect().right + MARGIN - document.documentElement.clientWidth;
  box.style.translate = `${-Math.max(0, over)}px`;
}

interface Props {
  of: string;
  /** What to press. */
  sign?: string;
  children: ReactNode;
}

/**
 * An explanation behind a small sign. It opens on hover, on keyboard focus and on a tap, and Escape closes it.
 * A warning, or something unknown, never stands in here alone.
 */
export function Help({ of, sign = "?", children }: Props) {
  const id = useId();
  const text = useRef<HTMLSpanElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  useLayoutEffect(() => {
    if (isOpen) keepInside(text.current);
  }, [isOpen]);
  const open = () => {
    setIsOpen(true);
  };
  const close = () => {
    setIsOpen(false);
  };
  return (
    <span className="help" onMouseEnter={open} onMouseLeave={close}>
      <button
        type="button"
        aria-label={texts().home.helpAbout(of)}
        aria-describedby={id}
        onFocus={open}
        onBlur={close}
        onClick={open}
        onKeyDown={(event) => {
          if (event.key !== "Escape" || !isOpen) return;
          event.preventDefault(); // Escape also leaves the page.
          close();
        }}
      >
        {sign}
      </button>
      <span role="tooltip" id={id} ref={text} hidden={!isOpen}>
        {children}
      </span>
    </span>
  );
}
