import type { HomeType } from "./api";

const number = new Intl.NumberFormat("da-DK", { maximumFractionDigits: 0 });

export const formatNumber = (value: number) => number.format(value);
export const formatKroner = (value: number) => `${number.format(value)} kr.`;
export const formatArea = (value: number) => `${number.format(value)} m²`;

export const HOME_TYPE_NAMES: Record<HomeType, string> = {
  house: "House",
  terraced_house: "Terraced house",
};
