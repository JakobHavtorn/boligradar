import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { send, type StopPlace } from "../api";
import { PlaceMap } from "../map/PlaceMap";
import { texts } from "../texts";

type Found = Pick<StopPlace, "address" | "point">;

interface Props {
  /** Those that are there already, to show on the map. */
  places: StopPlace[];
  /** Whether the answer can be used. */
  isReady?: boolean;
  onFind: (found: Found) => void;
  onCancel?: () => void;
}

/** Finds the position of a place, by its address or on the map. */
export function PlaceFinder({ places, isReady = true, onFind, onCancel }: Props) {
  const [street, setStreet] = useState("");
  const [postcode, setPostcode] = useState("");
  const [isOnMap, setIsOnMap] = useState(false);
  const said = texts().editor.travel.finder;
  // The user can change the rest of the search while the register answers.
  const latest = useRef(onFind);
  useEffect(() => {
    latest.current = onFind;
  });
  const find = useMutation({
    mutationFn: (address: { street: string; postcode: string }) =>
      send<{ point: [number, number] }>("/api/places/find", "POST", address),
  });
  const canFind = isReady && street.trim() !== "" && /^\d{4}$/.test(postcode.trim()) && !find.isPending;
  return (
    <form
      className="place-finder"
      onSubmit={(event) => {
        event.preventDefault();
        if (!canFind) return;
        // Here, and not in the mutation, `onSuccess` does not run after the user cancels.
        find.mutate(
          { street: street.trim(), postcode: postcode.trim() },
          {
            onSuccess: ({ point }, asked) => {
              latest.current({ address: `${asked.street}, ${asked.postcode}`, point });
            },
          },
        );
      }}
    >
      <div className="row">
        <input
          type="text"
          className="street"
          aria-label={said.street}
          placeholder={said.street}
          value={street}
          readOnly={find.isPending}
          onChange={(event) => {
            setStreet(event.target.value);
          }}
        />
        <input
          type="text"
          className="postcode"
          inputMode="numeric"
          aria-label={said.postcode}
          placeholder="8000"
          value={postcode}
          readOnly={find.isPending}
          onChange={(event) => {
            setPostcode(event.target.value);
          }}
        />
        <button className="primary" disabled={!canFind}>
          {said.find}
        </button>
      </div>
      {find.error && <small role="alert">{find.error.message}</small>}
      <div className="row">
        <button
          type="button"
          disabled={!isReady}
          onClick={() => {
            setIsOnMap(true);
          }}
        >
          {said.choose}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel}>
            {said.cancel}
          </button>
        )}
      </div>
      <small>{said.note}</small>
      {isOnMap && (
        <PlaceMap
          places={places}
          onChoose={(point) => {
            setIsOnMap(false);
            onFind({ address: "", point });
          }}
          onClose={() => {
            setIsOnMap(false);
          }}
        />
      )}
    </form>
  );
}
