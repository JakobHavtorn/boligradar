import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import type { OwnQuestion } from "../ownQuestions";
import { fakeApi, search, words } from "../test/fakeApi";
import { OwnQuestionSection } from "./OwnQuestionSection";

const BIKE: OwnQuestion = {
  key: "own_1",
  name: words("Cargo bike"),
  text: "Is there room for a cargo bike?",
  yes: 3,
  no: 1,
  not_stated: 20,
  waiting: 5,
};

function show(questions: OwnQuestion[], searches = [search()]) {
  const { own } = fakeApi(searches);
  own.questions = questions;
  render(
    <QueryClientProvider client={new QueryClient()}>
      <OwnQuestionSection />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), own };
}

it("adds a question by keyboard, with a hint to what is there already", async () => {
  const { user, own } = show([]);
  own.similar = [words("Lift")];
  screen.getByRole("button", { name: "Add a question" }).focus();
  await user.keyboard("{Enter}Is there a lift?");
  expect(await screen.findByText(/Boligradar already has: Lift/)).toBeTruthy();
  await user.keyboard("{Tab}{Tab}Our lift{Enter}");
  expect(await screen.findByRole("group", { name: "Question: Our lift" })).toBeTruthy();
  expect(screen.queryByRole("form")).toBeNull();
  expect(document.activeElement?.textContent).toBe("Add a question");
});

it("says how many homes have an answer", async () => {
  show([BIKE]);
  expect(
    await screen.findByText("Yes for 3, no for 1, not stated for 20. 5 homes wait for a reading"),
  ).toBeTruthy();
  expect(await screen.findByText(/No model is on/)).toBeTruthy();
});

it("names the searches before it removes a question that they use", async () => {
  const must = [{ field: "own_1", op: "=", value: true, if_unknown: "flag" } as const];
  const { user, own } = show([BIKE], [search({ name: "Town", must }), search({ name: "Country" })]);
  const removeIt = await screen.findByRole("button", { name: "Remove the question Cargo bike" });
  await waitFor(async () => {
    await user.click(removeIt);
    expect(screen.getByText(/This search uses it: Town/)).toBeTruthy();
  });
  expect(document.activeElement?.textContent).toBe("Keep it");
  await user.keyboard("{Enter}");
  expect(own.questions).toHaveLength(1);
  await user.click(removeIt);
  await user.click(screen.getByRole("button", { name: "Remove it" }));
  await waitFor(() => {
    expect(own.questions).toHaveLength(0);
  });
});
