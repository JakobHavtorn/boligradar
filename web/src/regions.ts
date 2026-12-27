import type { Region } from "./api";

/** Whether no other region has this name. `at` is the place of the region itself, if it has one. */
export const isNameFree = (regions: Region[], name: string, at: number | null = null) =>
  regions.every((one, index) => index === at || one.name.toLowerCase() !== name.toLowerCase());

export function freeName(regions: Region[]): string {
  let number = regions.length + 1;
  while (!isNameFree(regions, `Region ${number}`)) number += 1;
  return `Region ${number}`;
}
