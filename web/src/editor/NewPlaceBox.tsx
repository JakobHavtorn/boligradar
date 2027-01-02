import { useEffect, useRef, useState } from "react";

import type { StopPlace } from "../api";
import { withNumber } from "../names";
import { canBeCalled } from "../travel";
import { PlaceFinder } from "./PlaceFinder";
import { RemoveButton } from "./RemoveButton";
import { texts } from "../texts";

interface Props {
  places: StopPlace[];
  onAdd: (place: StopPlace) => void;
  onCancel: () => void;
}

/** A fixed place that has no position yet. */
export function NewPlaceBox({ places, onAdd, onCancel }: Props) {
  const said = texts().editor.travel;
  const [typed, setTyped] = useState(() => withNumber(places, said.work));
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    field.current?.focus();
  }, []);
  const name = typed.trim();
  const isValid = canBeCalled(places, name);
  return (
    <div className="box" role="group" aria-label={said.newPlace}>
      <div className="row">
        <input
          type="text"
          ref={field}
          aria-label={said.nameOfNew}
          aria-invalid={!isValid}
          value={typed}
          onFocus={(event) => {
            event.target.select();
          }}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
        <RemoveButton label={said.doNotAdd} onRemove={onCancel} />
      </div>
      {!isValid && <small role="alert">{said.needsOwnName}</small>}
      <PlaceFinder
        places={places}
        isReady={isValid}
        onFind={(found) => {
          onAdd({ name, kind: null, on_the_way: false, in_district: false, ...found });
        }}
      />
    </div>
  );
}
