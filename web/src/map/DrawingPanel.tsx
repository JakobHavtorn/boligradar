import { LongList } from "../LongList";
import { useEffect, useRef, useState } from "react";

import type { Region } from "../api";
import { useShortcuts } from "../shortcuts";
import { texts } from "../texts";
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
  const said = texts().map.draw;
  useShortcuts({ Escape: onCancel });
  const again = onAgain && <button onClick={onAgain}>{said.drawAgain}</button>;
  return (
    <div className="map-note drawing-panel" role="group" aria-label={said.group}>
      {problem && <p role="alert">{problem}</p>}
      {!problem && !checked && <p role="status">{isChecking ? said.looksUp : said.drawAround}</p>}
      {checked && !problem ? (
        <SaveForm {...props} checked={checked} again={again} />
      ) : (
        <div className="row">
          {problem && again}
          <button onClick={onCancel}>{problem && !onAgain ? said.close : said.cancel}</button>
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
  const said = texts().map.draw;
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
        {said.name}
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
      {!isUsable && <p role="alert">{chosen === "" ? said.giveName : said.otherName}</p>}
      <p>
        {homes === 1 ? said.insideOne : said.insideMany(homes)}
        {unplaced > 0 && said.unplaced(unplaced)}
      </p>
      {fresh.length === 0 ? (
        <p>{said.collectedAll}</p>
      ) : (
        <div>
          {postcodes.length === 1 ? said.touchesOne : said.touchesMany(postcodes.length)} {said.notCollected}{" "}
          <LongList names={fresh} many={said.ofThem} />
        </div>
      )}
      {fresh.length > MANY && <p role="alert">{said.many(fresh.length)}</p>}
      <div className="row">
        <button className="primary" disabled={!isUsable}>
          {fresh.length === 0
            ? said.save
            : fresh.length > MANY
              ? said.collectAll(fresh.length)
              : said.saveCollect}
        </button>
        {again}
        <button type="button" onClick={onCancel}>
          {said.cancel}
        </button>
      </div>
    </form>
  );
}
