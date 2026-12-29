import { LongList } from "../LongList";
import { useEffect, useRef, useState } from "react";

import type { Region } from "../api";
import { useShortcuts } from "../shortcuts";
import type { CheckedDrawing } from "./drawing";

/** From this many new postcodes, collecting takes so long that the user must ask for it. */
const MANY = 10;

interface Props {
  /** Why the user cannot draw, or why the drawing cannot be used. */
  problem: string | null;
  isChecking: boolean;
  /** `undefined` until the user has drawn something that can be a region. */
  checked: CheckedDrawing | undefined;
  /** The name to start with. */
  name: string;
  isNameFree: (name: string) => boolean;
  /** Without it, drawing again does not help. */
  onAgain: (() => void) | undefined;
  onSave: (region: Region) => void;
  onCancel: () => void;
}

/** Leads through a drawing: draw, look at what it means, name it, save it. */
export function DrawingPanel(props: Props) {
  const { problem, isChecking, checked, onAgain, onCancel } = props;
  useShortcuts({ Escape: onCancel });
  const again = onAgain && <button onClick={onAgain}>Draw again</button>;
  return (
    <div className="map-note drawing-panel" role="group" aria-label="Draw a region">
      {problem && <p role="alert">{problem}</p>}
      {!problem && !checked && (
        <p role="status">
          {isChecking
            ? "Looks up the postcodes"
            : "Draw around the area with the mouse or a finger. The line closes by itself."}
        </p>
      )}
      {checked && !problem ? (
        <SaveForm {...props} checked={checked} again={again} />
      ) : (
        <div className="row">
          {problem && again}
          <button onClick={onCancel}>{problem && !onAgain ? "Close" : "Cancel"}</button>
        </div>
      )}
    </div>
  );
}

function SaveForm({
  checked,
  name,
  isNameFree,
  onSave,
  onCancel,
  again,
}: Props & { checked: CheckedDrawing; again: React.ReactNode }) {
  const { drawing, postcodes, new_postcodes: fresh, homes, unplaced } = checked;
  const [typed, setTyped] = useState(name);
  const field = useRef<HTMLInputElement>(null);
  const chosen = typed.trim();
  const isUsable = chosen !== "" && isNameFree(chosen);
  useEffect(() => {
    field.current?.select();
  }, []);
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (isUsable) onSave({ name: chosen, postcodes, municipalities: [], drawing });
      }}
    >
      <label>
        Name of the region
        <input
          ref={field}
          type="text"
          value={typed}
          aria-invalid={!isUsable}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") onCancel();
          }}
        />
      </label>
      {!isUsable && <p role="alert">{chosen === "" ? "Give it a name." : "Another region has this name."}</p>}
      <p>
        {homes === 1 ? "1 collected home is" : `${homes} collected homes are`} inside.
        {unplaced > 0 &&
          ` For ${unplaced} more in these postcodes, we do not know the place. They show with a mark.`}
      </p>
      {fresh.length === 0 ? (
        <p>We have collected all its postcodes.</p>
      ) : (
        <div>
          It touches {postcodes.length === 1 ? "1 postcode" : `${postcodes.length} postcodes`}. More homes can
          come, because we have not collected <LongList names={fresh} many="of them" />
        </div>
      )}
      {fresh.length > MANY && (
        <p role="alert">Collecting {fresh.length} postcodes takes long. A smaller drawing is faster.</p>
      )}
      <div className="row">
        <button className="primary" disabled={!isUsable}>
          {fresh.length === 0
            ? "Save"
            : fresh.length > MANY
              ? `Collect all ${fresh.length} and save`
              : "Save and collect"}
        </button>
        {again}
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
