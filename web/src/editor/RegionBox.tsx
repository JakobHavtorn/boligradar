import { useState } from "react";

import type { Region } from "../api";
import { LongList } from "../LongList";
import { AddMenu } from "./AddMenu";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";

interface Props {
  region: Region;
  municipalities: Record<string, string>;
  /** Collected homes in the region. */
  homes: number | undefined;
  isNameFree: (name: string) => boolean;
  onChange: (region: Region) => void;
  onRemove: () => void;
  onDraw: () => void;
}

export function RegionBox({ region, municipalities, homes, isNameFree, onChange, onRemove, onDraw }: Props) {
  const [problem, setProblem] = useState("");
  const free = Object.entries(municipalities)
    .filter(([code]) => !region.municipalities.includes(code))
    .sort(([, a], [, b]) => a.localeCompare(b, "da-DK"));
  return (
    <div className="box" role="group" aria-label={`Region ${region.name}`}>
      <div className="row">
        <TextField
          label="Name of the region"
          value={region.name}
          isValid={(name) => name !== "" && isNameFree(name)}
          onChange={(name) => {
            onChange({ ...region, name });
          }}
        />
        <small>{homes ?? 0} homes</small>
        <RemoveButton label={`Remove the region ${region.name}`} onRemove={onRemove} />
      </div>
      {region.drawing ? (
        <div className="row spread">
          <small>
            Drawn on the map. It touches <LongList names={region.postcodes} many="postcodes" />
          </small>
          <button onClick={onDraw}>Draw again</button>
        </div>
      ) : (
        <>
          <div>
            <small>Postcodes</small>
            <TextField
              label="Postcodes"
              value={region.postcodes.join(", ")}
              placeholder="8000, 8200"
              isValid={(text) => {
                const wrong = split(text).filter((code) => !/^\d{4}$/.test(code));
                setProblem(wrong.length ? `${wrong.join(", ")} is not a postcode of four digits.` : "");
                return wrong.length === 0;
              }}
              onChange={(text) => {
                onChange({ ...region, postcodes: [...new Set(split(text))] });
              }}
            />
          </div>
          {problem && <small role="alert">{problem}</small>}
          <div className="row">
            {region.municipalities.map((code) => (
              <span className="chip" key={code}>
                {municipalities[code]}
                <RemoveButton
                  label={`Remove ${municipalities[code] ?? code}`}
                  onRemove={() => {
                    onChange({
                      ...region,
                      municipalities: region.municipalities.filter((one) => one !== code),
                    });
                  }}
                />
              </span>
            ))}
            <AddMenu
              label="Add a municipality"
              onAdd={(code) => {
                onChange({ ...region, municipalities: [...region.municipalities, code] });
              }}
            >
              {free.map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </AddMenu>
          </div>
        </>
      )}
    </div>
  );
}

const split = (text: string) => text.split(/[\s,;]+/).filter(Boolean);
