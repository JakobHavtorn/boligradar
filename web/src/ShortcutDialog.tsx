import { useEffect, useRef } from "react";

const SHORTCUTS: [keys: string, action: string][] = [
  ["g", "Go to the list of homes"],
  ["↑ ↓ or j k", "Move through the homes"],
  ["Enter", "Open the home"],
  ["Esc", "Back to the list"],
  ["?", "Show this list"],
];

export function ShortcutDialog({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="shortcuts-title">
      <h2 id="shortcuts-title">Keyboard</h2>
      <dl>
        {SHORTCUTS.map(([keys, action]) => (
          <div key={keys}>
            <dt>
              <kbd>{keys}</kbd>
            </dt>
            <dd>{action}</dd>
          </div>
        ))}
      </dl>
      <form method="dialog">
        <button className="primary">Close</button>
      </form>
    </dialog>
  );
}
