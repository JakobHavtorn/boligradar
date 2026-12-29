/** Bars of equal width, whose borders are round numbers. */
export interface Histogram {
  low: number;
  high: number;
  width: number;
  counts: number[];
}

const MOST_BARS = 12;

/** Counts the values in bars. The range also holds `others`, such as a mark that is no value of its own. */
export function histogramOf(values: number[], others: number[] = []): Histogram {
  const all = [...values, ...others];
  const [least, most] = [Math.min(...all), Math.max(...all)];
  const width = roundWidth((most - least) / MOST_BARS);
  const low = Math.floor(least / width) * width;
  const counts = Array.from({ length: Math.floor((most - low) / width) + 1 }, () => 0);
  for (const value of values) {
    const at = Math.floor((value - low) / width);
    counts[at] = (counts[at] ?? 0) + 1;
  }
  return { low, high: low + counts.length * width, width, counts };
}

/** The first of 1, 2, 5, 10, 20 and so on that is wide enough. */
function roundWidth(least: number): number {
  const power = 10 ** Math.floor(Math.log10(Math.max(least, 1)));
  return ([1, 2, 5].find((step) => step * power >= least) ?? 10) * power;
}

export function medianOf(values: number[]): number {
  const sorted = values.toSorted((one, other) => one - other);
  const middle = sorted.length / 2;
  const at = (index: number) => sorted[index] ?? 0;
  return sorted.length % 2 === 1 ? at(Math.floor(middle)) : (at(middle - 1) + at(middle)) / 2;
}
