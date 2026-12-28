/** Cuts a text at the quotes, so that the page can mark them. Quotes can overlap, and one can be gone. */
export function markedParts(text: string, quotes: string[]): { text: string; isQuote: boolean }[] {
  const ranges = quotes
    .map((quote) => ({ start: quote ? text.indexOf(quote) : -1, length: quote.length }))
    .filter(({ start }) => start >= 0)
    .sort((one, other) => one.start - other.start);
  const parts: { text: string; isQuote: boolean }[] = [];
  let at = 0;
  for (const { start, length } of ranges) {
    const end = start + length;
    if (end <= at) continue;
    if (start > at) parts.push({ text: text.slice(at, start), isQuote: false });
    parts.push({ text: text.slice(Math.max(at, start), end), isQuote: true });
    at = end;
  }
  if (at < text.length) parts.push({ text: text.slice(at), isQuote: false });
  return parts;
}
