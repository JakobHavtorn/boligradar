import { useEffect, useId, useRef, type ComponentProps, type ReactNode } from "react";

import { texts } from "./texts";

type Props = Omit<ComponentProps<"dialog">, "ref" | "open"> & { onClose: () => void };

/**
 * A window on top of the page. Escape, a button of a form with the method "dialog", and a click outside it
 * close it. The focus then goes back to where it was.
 */
export function Dialog({ children, ...rest }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (!dialog.current) return;
    dialog.current.showModal();
    return closeByClickOutside(dialog.current);
  }, []);
  return (
    <dialog {...rest} ref={dialog}>
      {children}
    </dialog>
  );
}

/** A window of the sidebar. Its title comes first, then a text that says what the window is for, then its parts, and
 * Close comes last, on the right. */
export function Sheet({
  title,
  intro,
  className = "",
  onClose,
  children,
}: {
  title: string;
  /** What the window is for, in a sentence or two. */
  intro?: ReactNode;
  className?: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <Dialog onClose={onClose} aria-labelledby={id} className={`sheet ${className}`.trim()}>
      <h2 id={id}>{title}</h2>
      {intro && <p className="intro">{intro}</p>}
      {children}
      <Close />
    </Dialog>
  );
}

/** The way out of a window of the sidebar. Escape and a click outside it close the window too. */
export function Close() {
  return (
    <form method="dialog">
      <button>{texts().windows.close}</button>
    </form>
  );
}

/** Returns what takes the listeners away. A drag that starts inside, such as over a map, closes nothing. */
function closeByClickOutside(dialog: HTMLDialogElement): () => void {
  // The dialog itself is the target of a click on its padding too, so only the place tells them apart.
  const isOutside = ({ target, clientX, clientY }: MouseEvent) => {
    const { left, right, top, bottom } = dialog.getBoundingClientRect();
    return target === dialog && (clientX < left || clientX > right || clientY < top || clientY > bottom);
  };
  let isPressedOutside = false;
  const onMouseDown = (event: MouseEvent) => {
    isPressedOutside = isOutside(event);
  };
  const onClick = (event: MouseEvent) => {
    if (isPressedOutside && isOutside(event)) dialog.close();
    isPressedOutside = false;
  };
  dialog.addEventListener("mousedown", onMouseDown);
  dialog.addEventListener("click", onClick);
  return () => {
    dialog.removeEventListener("mousedown", onMouseDown);
    dialog.removeEventListener("click", onClick);
  };
}
