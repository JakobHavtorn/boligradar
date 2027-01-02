/** Matching tags for the field that adds a tag, by what the user has typed. */

/** The rules of the match, in the order that ranks them. A lower rule number is a better match. */
export const Rule = {
  /** The name starts with the typed text. */
  Starts: 1,
  /** A word of the name starts with it. */
  WordStarts: 2,
  /** The name contains it. */
  Contains: 3,
  /** Its letters come in order in the name, with gaps. */
  InOrder: 4,
  /** One letter is wrong, missing or extra, for a typed text of 4 letters or more. */
  OneChange: 5,
} as const;
export type Rule = (typeof Rule)[keyof typeof Rule];

/**
 * One letter of a name, in the form that the match compares: lower case, without accents, with one
 * space where the name has many. "æ", "ø" and "å" are letters of their own in Danish, not accents,
 * so they stay. A letter can fold to none, as a combining mark on its own.
 */
function foldLetter(letter: string): string {
  const lower = letter.toLocaleLowerCase();
  if ("æøå".includes(lower)) return lower;
  return lower.normalize("NFD").replace(/\p{M}/gu, "");
}

/**
 * A name in the form that the match compares: lower case, without accents, and with one space
 * where the user typed many. "æ", "ø" and "å" stay letters of their own.
 */
export function normalizeTag(name: string): string {
  return Array.from(name.toLocaleLowerCase(), foldLetter).join("").replace(/\s+/g, " ").trim();
}

/** The typed text equals the name, ignoring case, accents and extra spaces. */
export function isSameTag(typed: string, name: string): boolean {
  const want = normalizeTag(typed);
  return want !== "" && want === normalizeTag(name);
}

/**
 * How well the typed text matches a name, by the rules above. A typed text that matches no rule
 * gives 0, so no line shows.
 */
export function matchRule(typed: string, name: string): Rule | 0 {
  const want = normalizeTag(typed);
  const have = normalizeTag(name);
  if (want === "" || have === "") return 0;
  if (have.startsWith(want)) return Rule.Starts;
  if (have.split(" ").some((word) => word.startsWith(want))) return Rule.WordStarts;
  if (have.includes(want)) return Rule.Contains;
  if (lettersInOrder(want, have)) return Rule.InOrder;
  if (want.length >= 4 && isNearStart(want, have)) return Rule.OneChange;
  return 0;
}

/** The letters of `want` come in order in `have`, with gaps. */
function lettersInOrder(want: string, have: string): boolean {
  let at = 0;
  for (const letter of have) {
    if (letter === want[at]) at += 1;
    if (at === want.length) return true;
  }
  return false;
}

/** `want` is the start of `have` with one letter wrong, missing or extra. */
function isNearStart(want: string, have: string): boolean {
  return [want.length - 1, want.length, want.length + 1].some((length) =>
    isOneChange(want, have.slice(0, length)),
  );
}

/** Whether two words differ by one edit at most. Gives up as soon as no way is left for it. */
function isOneChange(want: string, have: string): boolean {
  let before = Array.from({ length: have.length + 1 }, (_, at) => at);
  for (let i = 1; i <= want.length; i++) {
    const now: number[] = [i];
    for (let j = 1; j <= have.length; j++) {
      now[j] = Math.min(
        (before[j] ?? Infinity) + 1, // take a letter of the name away
        (now[j - 1] ?? Infinity) + 1, // type a letter more
        (before[j - 1] ?? Infinity) + (want[i - 1] === have[j - 1] ? 0 : 1), // type a wrong letter
      );
    }
    // Each edit path passes one cell of every row, so one row without a short way ends the search.
    if (Math.min(...now) > 1) return false;
    before = now;
  }
  return (before[have.length] ?? Infinity) <= 1;
}

/** One letter of the name: where it stands in the original name, and its form that the match compares. */
interface Letter {
  at: number;
  text: string;
}

/** The letters of the name in the form of the match, each with its place in the original name. */
function foldedName(name: string): Letter[] {
  const letters: Letter[] = [];
  Array.from(name).forEach((letter, at) => {
    const text = foldLetter(letter);
    // One space where the name has many, as `normalizeTag` does.
    if (text === " " && letters.at(-1)?.text === " ") return;
    if (text !== "") letters.push({ at, text });
  });
  return letters;
}

/**
 * Which letters of the original name the typed text matched, for the bold in the list. `null` when
 * the typed text matches nothing. The letters that the match lines up stand in bold; a letter that
 * it skips, or that is wrong, does not.
 */
export function matchedLetters(typed: string, name: string): boolean[] | null {
  const want = normalizeTag(typed);
  if (want === "") return null;
  const letters = foldedName(name);
  const marks = Array.from({ length: Array.from(name).length }, () => false);
  const flat = letters.flatMap((letter) => [...letter.text].map((part) => ({ part, at: letter.at })));
  // Rules 1 to 3 line the letters up without gaps: the first place where the typed text stands whole.
  const whole = flat
    .map((one) => one.part)
    .join("")
    .indexOf(want);
  if (whole >= 0) {
    flat.slice(whole, whole + want.length).forEach((one) => {
      marks[one.at] = true;
    });
    return marks;
  }
  // Rule 4, the gaps: the letters that line up in order, taken from the left.
  let at = 0;
  for (const one of flat) {
    if (one.part === want[at]) {
      marks[one.at] = true;
      at += 1;
    }
    if (at === want.length) return marks;
  }
  // Rule 5, one letter wrong, missing or extra: the letters that the change leaves stand in bold.
  for (const length of [want.length - 1, want.length, want.length + 1]) {
    if (length < 0) continue;
    const part = flat.slice(0, length);
    if (part.length !== length) continue;
    const change = oneChangedLetter(want, part.map((one) => one.part).join(""));
    if (change === undefined) continue;
    part.forEach((one, i) => {
      if (i !== change) marks[one.at] = true;
    });
    return marks;
  }
  return null;
}

/**
 * Where the one wrong, missing or extra letter of `want` stands in `have`, when they differ by it.
 * -1 when every letter of `have` is matched, because the extra letter is not in the name.
 */
function oneChangedLetter(want: string, have: string): number | undefined {
  if (want.length === have.length) {
    // One wrong letter: every other letter of the name lines up with it.
    const changes = [...want].map((_, i) => (want[i] === have[i] ? -1 : i)).filter((i) => i >= 0);
    return changes.length === 1 ? changes[0] : undefined;
  }
  if (want.length === have.length + 1) {
    // One letter more typed: taking it away gives the whole name.
    const at = [...want].findIndex(
      (_, i) => want.slice(0, i) === have.slice(0, i) && want.slice(i + 1) === have.slice(i),
    );
    return at === -1 ? undefined : -1;
  }
  if (want.length === have.length - 1) {
    // One letter of the name left out: it stands where the parts around it line up.
    const at = [...want].findIndex((_, i) => want[i] !== have[i]);
    if (at === -1) return have.length - 1;
    return want.slice(at) === have.slice(at + 1) ? at : undefined;
  }
  return undefined;
}
