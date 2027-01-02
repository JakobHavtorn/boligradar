import { texts } from "./texts";

/** The noise map has steps of 5 dB, and the last one has no end. */
export const noiseStep = (from: number) => {
  const words = texts().home.noiseSteps;
  return from >= 75 ? words.orMore(from) : words.range(from, from + 5);
};
