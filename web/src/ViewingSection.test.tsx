import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { useNoteBook } from "./noteBook";
import { fakeApi, house, row, search } from "./test/fakeApi";
import { ViewingSection, type Preparation } from "./ViewingSection";

const MADE: Preparation = {
  at: "2026-12-28T10:00:00Z",
  is_old: false,
  is_private_open: true,
  reasons_for: 3,
  reasons_against: 2,
  disagreements: 1,
  questions: [
    { danish: "Hvor gammelt er taget?", english: "How old is the roof?" },
    { danish: "Er der fugt i kælderen?", english: "Is the basement damp?" },
  ],
};

const HOME = house(row(1), {
  notes: { text: "", questions: [{ text: "hvor gammelt er TAGET", is_answered: true }] },
});

function Section() {
  const notes = useNoteBook(HOME);
  return (
    <>
      <ViewingSection search={1} house={HOME} notes={notes} />
      <ul>
        {notes.notes.questions.map((one) => (
          <li key={one.text}>{one.text}</li>
        ))}
      </ul>
    </>
  );
}

function show(last: Preparation | null) {
  const { model, viewing } = fakeApi([search()]);
  model.is_on = true;
  viewing.last = last;
  viewing.next = MADE;
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Section />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), viewing };
}

it("prepares a page, and puts only new questions on the list", async () => {
  const { user, viewing } = show(null);
  await user.click(await screen.findByRole("button", { name: "Prepare a viewing" }));
  expect(await screen.findByText(/3 for, 2 against, 1 disagreement, 2 questions/)).toBeTruthy();
  expect(viewing.asked).toEqual([{ is_private_open: true }]);
  await waitFor(() => {
    expect(screen.getAllByRole("listitem").map((one) => one.textContent)).toEqual([
      "hvor gammelt er TAGET",
      "Er der fugt i kælderen?",
    ]);
  });
  const link = screen.getByRole("link", { name: /Save it as a file/ });
  expect(link.getAttribute("href")).toBe("/api/searches/1/homes/1/viewing/page?as_file=true");
});

it("says that the data has changed", async () => {
  show({ ...MADE, is_old: true });
  expect(await screen.findByText(/The data has changed since/)).toBeTruthy();
  expect(screen.getByRole("button", { name: "Prepare it again" })).toBeTruthy();
});
