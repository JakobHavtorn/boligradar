import { describe, expect, it } from "vitest";

import { isSameTag, matchedLetters, matchRule, normalizeTag, Rule } from "./tagMatch";

describe("normalizeTag", () => {
  it("folds case and accents, and squeezes spaces", () => {
    expect(normalizeTag("Roof")).toBe("roof");
    expect(normalizeTag("Résumé")).toBe("resume");
    expect(normalizeTag("Öl")).toBe("ol");
    expect(normalizeTag("  near   the  coast ")).toBe("near the coast");
  });

  it("keeps æ, ø and å as letters of their own", () => {
    expect(normalizeTag("Rød")).toBe("rød");
    expect(normalizeTag("Ærø")).toBe("ærø");
    expect(normalizeTag("Århus")).toBe("århus");
  });
});

describe("isSameTag", () => {
  it("equals the name ignoring case, accents and extra spaces", () => {
    expect(isSameTag("roof", "Roof")).toBe(true);
    expect(isSameTag("resume", "Résumé")).toBe(true);
    expect(isSameTag(" roof ", "Roof")).toBe(true);
    expect(isSameTag("roofs", "Roof")).toBe(false);
    expect(isSameTag("", "Roof")).toBe(false);
  });

  it("does not equal a name that differs by æ, ø or å", () => {
    expect(isSameTag("rod", "Rød")).toBe(false);
    expect(isSameTag("aeroe", "Ærø")).toBe(false);
  });
});

describe("matchRule", () => {
  it("rule 1: the name starts with the typed text", () => {
    expect(matchRule("gar", "Garden")).toBe(Rule.Starts);
    expect(matchRule("garden", "Garden")).toBe(Rule.Starts);
    expect(matchRule("resume", "Résumé")).toBe(Rule.Starts);
  });

  it("rule 2: a word of the name starts with the typed text", () => {
    expect(matchRule("coast", "Near the coast")).toBe(Rule.WordStarts);
    expect(matchRule("the", "Near the coast")).toBe(Rule.WordStarts);
  });

  it("rule 3: the name contains the typed text", () => {
    expect(matchRule("oas", "Near the coast")).toBe(Rule.Contains);
    expect(matchRule("ear", "Near the coast")).toBe(Rule.Contains);
  });

  it("rule 4: the letters come in order, with gaps", () => {
    expect(matchRule("grdn", "Garden")).toBe(Rule.InOrder);
    expect(matchRule("nrthcst", "Near the coast")).toBe(Rule.InOrder);
  });

  it("rule 5: one letter is wrong, missing or extra, for 4 letters or more", () => {
    expect(matchRule("gsrden", "Garden")).toBe(Rule.OneChange); // wrong
    expect(matchRule("gardenx", "Garden")).toBe(Rule.OneChange); // extra
    expect(matchRule("grdn", "Garden")).not.toBe(Rule.OneChange); // the gaps rule is better
    expect(matchRule("grod", "Grød")).toBe(Rule.OneChange); // o where the tag has ø
  });

  it("takes the better rule when several match", () => {
    expect(matchRule("gardn", "Garden")).toBe(Rule.InOrder); // also rule 5, but rule 4 is better
    expect(matchRule("garden", "Garden")).toBe(Rule.Starts); // not contains
    expect(matchRule("garden", "Big garden")).toBe(Rule.WordStarts); // not contains
  });

  it("gives 0 for a typed text that matches no rule", () => {
    expect(matchRule("kitchen", "Garden")).toBe(0);
    expect(matchRule("rod", "Rød")).toBe(0); // 3 letters, and ø stays its own letter
    expect(matchRule("gsn", "Garden")).toBe(0); // 3 letters, so no wrong letter yet
    expect(matchRule("roofing work", "Roof")).toBe(0); // runs past the name by more than one letter
  });
});

describe("matchedLetters", () => {
  it("bolds the letters that the typed text lines up, with its gaps", () => {
    expect(matchedLetters("gar", "Garden")).toEqual([true, true, true, false, false, false]);
    expect(matchedLetters("grdn", "Garden")).toEqual([true, false, true, true, false, true]);
    expect(matchedLetters("garden", "Big garden")).toEqual([
      false,
      false,
      false,
      false,
      true,
      true,
      true,
      true,
      true,
      true,
    ]);
  });

  it("bolds the letters of the word that a rule-2 match lines up", () => {
    expect(matchedLetters("coast", "Near the coast")).toEqual([
      false,
      false,
      false,
      false,
      false,
      false,
      false,
      false,
      false,
      true,
      true,
      true,
      true,
      true,
    ]);
  });

  it("bolds everything but the wrong, missing or extra letter", () => {
    expect(matchedLetters("gsrden", "Garden")).toEqual([true, false, true, true, true, true]);
    expect(matchedLetters("gardenx", "Garden")).toEqual([true, true, true, true, true, true]);
    expect(matchedLetters("gardenn", "Garden")).toEqual([true, true, true, true, true, true]);
  });

  it("gives null when the typed text matches nothing", () => {
    expect(matchedLetters("kitchen", "Garden")).toBeNull();
  });
});
