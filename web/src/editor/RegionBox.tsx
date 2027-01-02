import { useState } from "react";

import type { Region } from "../api";
import { LongList } from "../LongList";
import { AddMenu } from "./AddMenu";
import { RemoveButton } from "./RemoveButton";
import { TextField } from "./TextField";
import { texts } from "../texts";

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
  const said = texts().editor.regions;
  const free = Object.entries(municipalities)
    .filter(([code]) => !region.municipalities.includes(code))
    .sort(([, a], [, b]) => a.localeCompare(b, "da-DK"));
  return (
    <div className="box" role="group" aria-label={said.groupLabel(region.name)}>
      <div className="row">
        <TextField
          label={said.name}
          value={region.name}
          isValid={(name) => name !== "" && isNameFree(name)}
          onChange={(name) => {
            onChange({ ...region, name });
          }}
        />
        <small>{said.homes(homes ?? 0)}</small>
        <RemoveButton label={said.remove(region.name)} onRemove={onRemove} />
      </div>
      {region.drawing ? (
        <div className="row spread">
          <small>
            {said.drawn} <LongList names={region.postcodes} many={said.postcodesWord} />
          </small>
          <button onClick={onDraw}>{said.drawAgain}</button>
        </div>
      ) : (
        <>
          <div>
            <small>{said.postcodes}</small>
            <TextField
              label={said.postcodes}
              value={region.postcodes.join(", ")}
              placeholder="8000, 8200"
              isValid={(text) => {
                const wrong = split(text).filter((code) => !/^\d{4}$/.test(code));
                setProblem(wrong.length ? said.notPostcode(wrong.join(", ")) : "");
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
                  label={texts().editor.regions.removeMunicipality(municipalities[code] ?? code)}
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
              label={said.addMunicipality}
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
