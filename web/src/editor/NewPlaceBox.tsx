import { useEffect, useRef, useState } from "react";

import type { StopPlace } from "../api";
import { withNumber } from "../names";
import { canBeCalled } from "../travel";
import { PlaceFinder } from "./PlaceFinder";
import { RemoveButton } from "./RemoveButton";

interface Props {
  places: StopPlace[];
  onAdd: (place: StopPlace) => void;
  onCancel: () => void;
}

/** A fixed place that has no position yet. */
export function NewPlaceBox({ places, onAdd, onCancel }: Props) {
  const [typed, setTyped] = useState(() => withNumber(places, "Work"));
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    field.current?.focus();
  }, []);
  const name = typed.trim();
  const isValid = canBeCalled(places, name);
  return (
    <div className="box" role="group" aria-label="New place">
      <div className="row">
        <input
          type="text"
          ref={field}
          aria-label="Name of the new place"
          aria-invalid={!isValid}
          value={typed}
          onFocus={(event) => {
            event.target.select();
          }}
          onChange={(event) => {
            setTyped(event.target.value);
          }}
        />
        <RemoveButton label="Do not add this place" onRemove={onCancel} />
      </div>
      {!isValid && <small role="alert">A place needs a name of its own.</small>}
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
