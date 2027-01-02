import { describe, expect, it } from "vitest";

import { da } from "./da";
import { en, type ServerText } from "./en";
import type { TextKey } from "../server";

const BOTH: Record<string, Record<TextKey, ServerText>> = { en: en.server, da: da.server };

/** Enough values for every template; a template that reaches past them shows "undefined". */
const VALUES = ["1", "2", "3", "4", "5", "6"];

describe.each(Object.entries(BOTH))("the server texts of %s", (_language, server) => {
  it("writes every sentence, also one with values", () => {
    for (const [key, template] of Object.entries(server)) {
      const written = typeof template === "string" ? template : template(...VALUES);
      expect(written, key).not.toContain("undefined");
      // "empty" is the one sentence that says nothing.
      if (key !== "empty") expect(written.length, key).toBeGreaterThan(0);
    }
  });
});
