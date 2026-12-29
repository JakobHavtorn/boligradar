import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { App } from "./App";
import { fakeApi, search } from "./test/fakeApi";

function show() {
  localStorage.setItem("boligradar:view", "table");
  const { unmount } = render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <App />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), unmount };
}
const notice = () => screen.queryByRole("region", { name: "Key for public registers" });

it("leads to the page that renews a key, and goes away when the key works again", async () => {
  const { key, collection } = fakeApi([search()]);
  key.state = "refused";
  collection.register_problem = "The address service refused the key.";
  const { user } = show();
  const link = await screen.findByRole("link", { name: "Look at it on Datafordeler" });
  expect(link.getAttribute("href")).toBe("https://account.example/");
  await screen.findByRole("button", { name: "Collect now" });
  // One message about one fault.
  expect(screen.queryByText("The address service refused the key.")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Check again" }));
  expect(await screen.findByText("Still the same.")).toBeDefined();
  key.renewed = true;
  await user.click(screen.getByRole("button", { name: "Check again" }));
  await waitFor(() => {
    expect(notice()).toBeNull();
  });
});

it("tells how to get a key, until the user has read it", async () => {
  fakeApi([search()]).key.state = "missing";
  const { user, unmount } = show();
  const link = await screen.findByRole("link", { name: /How to get a key/ });
  expect(link.getAttribute("href")).toBe("https://guide.example/");
  await user.click(screen.getByRole("button", { name: "Do not show this again" }));
  expect(notice()).toBeNull();
  unmount();
  show();
  await screen.findByRole("button", { name: "Collect now" });
  expect(notice()).toBeNull();
});

it.each(["works", "unknown"] as const)("says nothing about a key in the state %s", async (state) => {
  const { key, collection } = fakeApi([search()]);
  key.state = state;
  collection.register_problem = "The address service did not answer.";
  show();
  expect(await screen.findByText("The address service did not answer.")).toBeDefined();
  expect(notice()).toBeNull();
});
