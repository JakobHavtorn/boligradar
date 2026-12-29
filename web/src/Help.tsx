import { useId, useLayoutEffect, useRef, useState, type ReactNode } from "react";

const MARGIN = 8;

/**
 * An explanation behind a small sign. It opens on hover, on keyboard focus and on a tap, and Escape closes it.
 * A warning, or something unknown, never goes in here.
 */
export function Help({ of, children }: { of: string; children: ReactNode }) {
  const id = useId();
  const text = useRef<HTMLSpanElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  useLayoutEffect(() => {
    if (!isOpen || !text.current) return;
    text.current.style.translate = "0";
    const over = text.current.getBoundingClientRect().right + MARGIN - document.documentElement.clientWidth;
    text.current.style.translate = `${-Math.max(0, over)}px`;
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
        aria-label={`About ${of}`}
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
        ?
      </button>
      <span role="tooltip" id={id} ref={text} hidden={!isOpen}>
        {children}
      </span>
    </span>
  );
}
