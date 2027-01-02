import { Dialog } from "./Dialog";
import { texts } from "./texts";

export function ShortcutDialog({ onClose }: { onClose: () => void }) {
  const said = texts().windows.shortcuts;
  return (
    <Dialog onClose={onClose} aria-labelledby="shortcuts-title">
      <h2 id="shortcuts-title">{said.title}</h2>
      <dl>
        {said.list.map(([keys, action]) => (
          <div key={keys}>
            <dt>
              <kbd>{keys}</kbd>
            </dt>
            <dd>{action}</dd>
          </div>
        ))}
      </dl>
      <form method="dialog">
        <button className="primary">{texts().windows.close}</button>
      </form>
    </Dialog>
  );
}
