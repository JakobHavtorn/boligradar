/** The noise map has steps of 5 dB, and the last one has no end. */
export const noiseStep = (from: number) => (from >= 75 ? `${from} dB or more` : `${from} to ${from + 5} dB`);
