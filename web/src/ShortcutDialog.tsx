import { useEffect, useRef } from "react";

const SHORTCUTS: [keys: string, action: string][] = [
  ["1 to 9", "Open a search"],
  ["e", "Edit the search"],
  ["d", "Draw a region on the map"],
  ["m or t", "Show the homes on the map or in the table"],
  ["s", "Compare groups of homes side by side"],
  ["x", "Pick a home to compare, or take it away"],
  ["v", "Compare the picked homes side by side"],
  ["c", "Collect the homes again"],
  ["g", "Go to the list of homes"],
  ["↑ ↓ or j k", "Move through the homes"],
  ["Enter", "Open the home"],
  ["← → or k j", "On the page of a home: the previous or next home"],
  ["↑ ↓", "In a number field: change the number. With Shift: ten steps"],
  ["Esc", "Back to where you came from"],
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
