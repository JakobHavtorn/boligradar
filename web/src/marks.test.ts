import { expect, it } from "vitest";

import { markedParts } from "./marks";

const marked = (text: string, quotes: string[]) =>
  markedParts(text, quotes)
    .map((part) => (part.isQuote ? `[${part.text}]` : part.text))
    .join("");

it("marks each quote once, also when they overlap or are gone", () => {
  expect(marked("Taget er fra 2015. Haven er stor.", ["Haven er stor", "fra 2015"])).toBe(
    "Taget er [fra 2015]. [Haven er stor].",
  );
  expect(marked("en stor garage med lader", ["stor garage", "garage med lader"])).toBe(
    "en [stor garage][ med lader]",
  );
  expect(marked("en stor garage", ["garage", "stor garage"])).toBe("en [stor garage]");
  expect(marked("Haven er stor.", ["Taget", ""])).toBe("Haven er stor.");
});
