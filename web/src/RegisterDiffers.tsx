import type { Field, House } from "./api";
import { formatValue } from "./format";
import { texts } from "./texts";

/** What the building register says about the same fact, only when it says something else. */
export function RegisterDiffers({ field, house }: { field: Field; house: House }) {
  const value = registered(field.key, house);
  if (value === null || value === house.values[field.key]) return null;
  if (house.stated[field.key]?.some((one) => one.value === value)) return null;
  return <small className="other-value">{texts().home.registerDiffers(formatValue(field, value))}</small>;
}

function registered(key: string, { surroundings }: House): number | null {
  const found = surroundings.buildings?.found;
  if (!found) return null;
  if (key === "build_year") return found.main.build_year;
  if (key === "living_area" || key === "rooms" || key === "bathrooms" || key === "toilets") {
    return found.unit[key];
  }
  return null;
}
