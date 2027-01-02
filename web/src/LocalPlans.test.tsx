import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { expect, it } from "vitest";

import type { LocalPlan } from "./api";
import type { HomeDocument } from "./documents";
import { PlanDocuments, PlanProgress, type LocalPlansState } from "./LocalPlans";
import { fakeApi, search, words } from "./test/fakeApi";

const URL = "https://dokument.plandata.dk/a.pdf";
const PLAN = { number: "12", name: "Boliger", url: URL } as LocalPlan;

function show(changes: Partial<LocalPlansState>, page: ReactNode) {
  const { localPlans } = fakeApi([search()]);
  Object.assign(localPlans, { is_on: true }, changes);
  render(<QueryClientProvider client={new QueryClient()}>{page}</QueryClientProvider>);
  return { user: userEvent.setup(), localPlans };
}

it("shows how many plans are left, and stops them", async () => {
  const { user, localPlans } = show({ waiting: 50, is_fetching: true }, <PlanProgress />);
  expect((await screen.findByRole("status")).textContent).toBe(
    "Gets local plans slowly: 50 left, about 10 minutes",
  );
  localPlans.is_fetching = false;
  await user.click(screen.getByRole("button", { name: "Stop the plans" }));
  expect(await screen.findByText(/You stopped the local plans/)).toBeDefined();
  await user.click(screen.getByRole("button", { name: "Continue" }));
  expect(localPlans.is_stopped).toBe(false);
});

it("says why the plans wait", async () => {
  show({ waiting: 2, problem: words("The site answered 403") }, <PlanProgress />);
  expect((await screen.findByRole("alert")).textContent).toContain("The site answered 403");
  expect(screen.getByRole("button", { name: "Try the plans again" })).toBeDefined();
});

it("tells that each user needs a permission while it is off", async () => {
  show({ is_on: false }, <PlanDocuments plans={[PLAN]} documents={[]} />);
  expect(await screen.findByText(/When the authority allows it for you/)).toBeDefined();
});

it("leads to the file by hand when a plan could not be fetched", async () => {
  const failed = [{ url: URL, problem: words("It has more than 60 MB") }];
  show({ failed }, <PlanDocuments plans={[PLAN]} documents={[]} />);
  const text = (await screen.findByText(/could not be fetched/)).parentElement?.textContent;
  expect(text).toContain("It has more than 60 MB. Open the plan, save it, and add the file");
});

it("says nothing about a plan that is here", async () => {
  const documents = [{ url: URL } as HomeDocument];
  show(
    { is_fetching: true, waiting: 1 },
    <>
      <PlanProgress />
      <PlanDocuments plans={[PLAN]} documents={documents} />
    </>,
  );
  await screen.findByRole("status");
  expect(screen.queryByText(/document of the plan/)).toBeNull();
});
