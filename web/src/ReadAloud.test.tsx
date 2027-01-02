import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import type { Field } from "./api";
import type { AnswerPart, Exchange } from "./ask";
import { ReadAloud, SpeechHelp } from "./ReadAloud";
import { showLanguage } from "./language";
import { speechOf } from "./speech";

const FIELDS = new Map([
  [
    "price",
    { key: "price", label: { key: "raw", values: ["Price"] }, kind: "number", unit: "" } as unknown as Field,
  ],
]);

const answer = (parts: Partial<AnswerPart>[], changes: Partial<Exchange> = {}) =>
  ({
    parts: parts.map((part) => ({
      form: "paragraph",
      text: "",
      doubts: [],
      numbers: [],
      table: null,
      comparison: null,
      ...part,
    })),
    remarks: [],
    is_old: false,
    ...changes,
  }) as unknown as Exchange;

const voice = (name: string, lang: string, localService = true) =>
  ({ name, lang, localService, default: false }) as SpeechSynthesisVoice;
const SAMANTHA = voice("Samantha", "en-US");
const SARA = voice("Sara", "da-DK");

/** A browser with these voices. It says nothing until a test ends a passage. */
function speechWith(voices: SpeechSynthesisVoice[]) {
  const said: SpeechSynthesisUtterance[] = [];
  const cancel = vi.fn();
  vi.stubGlobal(
    "SpeechSynthesisUtterance",
    class {
      constructor(readonly text: string) {}
    },
  );
  vi.stubGlobal("speechSynthesis", {
    getVoices: () => [...voices],
    speak: (words: SpeechSynthesisUtterance) => said.push(words),
    cancel,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  });
  return { said, cancel, read: () => said.map(({ text, voice: one }) => [one?.name, text]) };
}

afterEach(() => {
  cleanup(); // While the invented voices are still there.
  vi.unstubAllGlobals();
});

it("reads the text, a Danish quote with a Danish voice, and the doubt, and leaves out the source", async () => {
  const { said, read } = speechWith([voice("Albert", "en-US"), SAMANTHA, SARA]);
  const text = "The agent writes “taget er fra 2015” about the roof.";
  const doubted = {
    form: "sentence" as const,
    text: "It costs 700 kr.",
    doubts: ["unknown_number" as const],
    numbers: ["700"],
  };
  render(<ReadAloud exchange={answer([{ text, source: "danbolig" }, doubted])} fields={FIELDS} />);
  await userEvent.setup().click(screen.getByRole("button", { name: "Read aloud" }));
  expect(read()).toEqual([
    ["Samantha", "The agent writes"],
    ["Sara", "“taget er fra 2015”"],
    ["Samantha", "about the roof. It costs 700 kr."],
    ["Samantha", "In doubt: Boligradar does not know this number: 700."],
  ]);
  act(() => {
    said.at(-1)?.onend?.({} as SpeechSynthesisEvent);
  });
  expect(screen.getByRole("button", { name: "Read aloud" })).toBeTruthy();
});

it("says its own words in the language of the page", () => {
  showLanguage("da");
  try {
    const doubted = {
      form: "sentence" as const,
      text: "Det koster 700 kr.",
      doubts: ["unknown_number" as const],
      numbers: ["700"],
    };
    const { passages } = speechOf(answer([doubted]), FIELDS);
    expect(passages).toEqual([
      { text: "Det koster 700 kr.", language: "da" },
      { text: "Usikkert: Boligradar kender ikke dette tal: 700.", language: "da" },
    ]);
  } finally {
    showLanguage("en");
  }
});

it("stops on the same button, and when the answer goes away", async () => {
  const user = userEvent.setup();
  const { cancel } = speechWith([SAMANTHA]);
  const { unmount } = render(<ReadAloud exchange={answer([{ text: "It is old." }])} fields={FIELDS} />);
  await user.click(screen.getByRole("button", { name: "Read aloud" }));
  cancel.mockClear();
  await user.keyboard("{Enter}");
  expect(cancel).toHaveBeenCalledOnce();
  await user.click(screen.getByRole("button", { name: "Read aloud" }));
  cancel.mockClear();
  unmount();
  expect(cancel).toHaveBeenCalledOnce();
});

it("reads a second answer while the first one is read", async () => {
  const user = userEvent.setup();
  const { said, cancel } = speechWith([SAMANTHA]);
  render(<ReadAloud exchange={answer([{ text: "The first is old." }])} fields={FIELDS} />);
  render(<ReadAloud exchange={answer([{ text: "The second is old." }])} fields={FIELDS} />);
  const [first, second] = screen.getAllByRole("button", { name: "Read aloud" }) as [HTMLElement, HTMLElement];
  await user.click(first);
  await user.click(second);
  cancel.mockClear();
  // The browser says only later that it stopped the first one.
  act(() => {
    said[0]?.onerror?.({ error: "interrupted" } as SpeechSynthesisErrorEvent);
  });
  expect(cancel).not.toHaveBeenCalled();
  expect(screen.getAllByRole("button").map((one) => one.title)).toEqual(["Read aloud", "Stop reading"]);
});

it("reads a table as rows", () => {
  const home = { id: 1, address: "Prøvevej 1, 8000 Aarhus C", search: null };
  const table = { fields: ["price"], rows: [{ home, values: [null] }] };
  const comparison = { columns: ["", "Now", "Later"], rows: [["Heating", "gas", "a heat pump"]] };
  const { passages } = speechOf(answer([{ text: "These are the homes.", table }, { comparison }]), FIELDS);
  expect(passages.map(({ text }) => text)).toEqual([
    "These are the homes.",
    "Prøvevej 1: Price unknown.",
    "Heating: Now gas, Later a heat pump.",
  ]);
});

it("has no button without a voice on this computer for the language, and the help says so", () => {
  const danish = answer([{ text: "Taget er fra 2015, og det er ikke nyt." }]);
  speechWith([SAMANTHA, voice("Google Dansk", "da-DK", false)]);
  render(<ReadAloud exchange={danish} fields={FIELDS} />);
  render(<SpeechHelp />);
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.getByText(/This computer has no Danish voice/)).toBeTruthy();
});

it("shows nothing in a browser without speech", () => {
  const { container } = render(<ReadAloud exchange={answer([{ text: "It is old." }])} fields={FIELDS} />);
  expect(container.innerHTML).toBe("");
});
