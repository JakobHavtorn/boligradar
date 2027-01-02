import { texts } from "./texts";

interface Named {
  name: string;
}

/** Whether nothing else has this name. `at` is the place of the thing itself, if it has one. */
export const isNameFree = (others: Named[], name: string, at: number | null = null) =>
  others.every((one, index) => index === at || one.name.toLowerCase() !== name.toLowerCase());

/** The name itself when it is free, and otherwise with a number behind it. */
export function withNumber(others: Named[], name: string): string {
  let number = 1;
  let free = name;
  while (!isNameFree(others, free)) free = `${name} ${(number += 1)}`;
  return free;
}

export function freeName(regions: Named[]): string {
  let number = regions.length + 1;
  while (!isNameFree(regions, texts().editor.regions.free(number))) number += 1;
  return texts().editor.regions.free(number);
}
