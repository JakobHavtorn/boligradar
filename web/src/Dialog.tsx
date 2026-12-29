import { useEffect, useRef, type ComponentProps } from "react";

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
