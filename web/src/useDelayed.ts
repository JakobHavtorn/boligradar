import { useEffect, useRef } from "react";

const DELAY = 400;

/**
 * Runs an action a moment after the last call with the same key, so that typing or dragging does not store
 * every step. Nothing gets lost: what still waits runs when the page closes or the component goes away.
 */
export function useDelayed() {
  const waiting = useRef(new Map<number, { timer: number; run: () => void }>());

  const cancel = (key: number) => {
    window.clearTimeout(waiting.current.get(key)?.timer);
    waiting.current.delete(key);
  };
  const later = (key: number, action: () => void) => {
    cancel(key);
    const run = () => {
      cancel(key);
      action();
    };
    waiting.current.set(key, { timer: window.setTimeout(run, DELAY), run });
  };

  useEffect(() => {
    const all = waiting.current;
    const runAll = () => {
      for (const { run } of [...all.values()]) run();
    };
    window.addEventListener("pagehide", runAll);
    return () => {
      window.removeEventListener("pagehide", runAll);
      runAll();
    };
  }, []);
  return { later, cancel };
}
