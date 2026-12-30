import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { WindowBack } from "./WindowBack";

const inWindow = (is: boolean) =>
  vi
    .spyOn(window, "matchMedia")
    .mockImplementation(
      (query) => ({ matches: is && query === "(display-mode: standalone)", media: query }) as MediaQueryList,
    );

it("goes back in the window of the installed app, which has no buttons of a browser", async () => {
  inWindow(true);
  const back = vi.spyOn(window.history, "back").mockImplementation(() => undefined);
  render(<WindowBack />);
  await userEvent.setup().click(screen.getByRole("button", { name: "← Back" }));
  expect(back).toHaveBeenCalledOnce();
});

it("leaves the button out in an ordinary tab", () => {
  inWindow(false);
  render(<WindowBack />);
  expect(screen.queryByRole("button")).toBeNull();
});
