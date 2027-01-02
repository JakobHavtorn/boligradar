import { Dialog } from "./Dialog";

const SHORTCUTS: [keys: string, action: string][] = [
  ["1 to 9", "Open a search"],
  ["e", "Edit the search"],
  ["d", "Draw a region on the map"],
  ["m or t", "Show the homes on the map or in the table"],
  ["s", "Compare groups of homes side by side"],
  ["x", "Pick a home to compare, or take it away"],
  ["f", "Make the home a favourite, or take the star away"],
  ["o", "Choose favourites or a tag, so that only those homes show"],
  ["v", "Compare the picked homes side by side"],
  ["a", "Ask the model about the home or the search on the page"],
  ["b", "Keep the sidebar open, or collapse it"],
  ["c", "Collect the homes again"],
  ["g", "Go to the list of homes"],
  ["↑ ↓ or j k", "Move through the homes"],
  ["Enter", "Open the home"],
  ["← → or k j", "On the page of a home: the previous or next home"],
  ["← →", "On an edge that you can drag: change the width"],
  ["↑ ↓", "In a number field: change the number. With Shift: ten steps"],
  ["Esc", "Back to where you came from. In a conversation: make it small"],
  ["?", "Show this list"],
];

export function ShortcutDialog({ onClose }: { onClose: () => void }) {
  return (
    <Dialog onClose={onClose} aria-labelledby="shortcuts-title">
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
    </Dialog>
  );
}
