import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";

import { DocumentSection } from "./DocumentSection";
import type { HomeDocument } from "./documents";
import { fakeApi, house, row, search, words } from "./test/fakeApi";

const report: HomeDocument = {
  id: 7,
  kind: "condition",
  label: words("Condition report"),
  name: "rapport.pdf",
  added: "2026-01-02T10:00:00+00:00",
  pages: 12,
  url: null,
  has_grades: true,
  advice: words("technical"),
  is_reading: false,
  pages_read: 0,
  problem: null,
  period_start: null,
  period_end: null,
  part: null,
  is_replaced: false,
  reading: {
    at: "2026-01-02T10:00:00+00:00",
    model: "small",
    has_pictures: false,
    findings: [
      {
        about: "Tag",
        quote: "Der er huller",
        page: 4,
        is_seen: false,
        grade: { label: words("K3: critical"), is_most_serious: true, is_seen: false },
      },
      { about: "Kælder", quote: "Væggen er fugtig", page: 6, is_seen: false, grade: null },
    ],
    unread: [{ reason: "no_text", pages: [2, 3] }],
    unproven: [9],
  },
};

function show(changes: Partial<HomeDocument>[]) {
  const { model } = fakeApi([search()]);
  model.is_on = true;
  const asked: unknown[] = [];
  const answer = fetch;
  vi.stubGlobal("fetch", (path: string, options: RequestInit = {}) => {
    if (path === "/api/documents/7/reading") asked.push(options.body);
    return answer(path, options);
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <DocumentSection
        house={{ ...house(row(1)), documents: changes.map((one) => ({ ...report, ...one })) }}
      />
    </QueryClientProvider>,
  );
  return { user: userEvent.setup(), asked };
}

it("says that serious remarks are not checked, and who gets a report", () => {
  show([]);
  expect(screen.getByText(/not checked/).parentElement?.textContent).toContain("tilstandsrapport");
  screen.getByText(/can name people/);
});

it("does not call a report checked when the model read none or only some of it", () => {
  const unread = [{ reason: "no_text" as const, pages: [1, 2] }];
  const reading = { at: report.added, model: "", has_pictures: false, findings: [], unread, unproven: [] };
  show([{ pages: 2, reading }]);
  expect(screen.getByText(/are not checked/).parentElement?.textContent).toContain("tilstandsrapport");
  expect(screen.queryByText(/found no remark/)).toBeNull();
  expect(screen.queryByText(/^Read on/)).toBeNull();
});

it("says that a report is partly checked while pages are missing", () => {
  show([{}]);
  expect(screen.getByText(/are partly checked/).parentElement?.textContent).toContain("tilstandsrapport");
  expect(screen.getByText(/are not checked/).parentElement?.textContent).not.toContain("tilstandsrapport");
});

it("shows each remark with its grade, its quote and its page", () => {
  show([{}]);
  const [roof, cellar] = screen.getAllByRole("listitem");
  if (!roof || !cellar) throw new Error("a remark is missing");
  expect(roof.textContent).toContain("K3: critical");
  expect(within(roof).getByRole("link", { name: "Page 4" }).getAttribute("href")).toBe(
    "/api/documents/7/file#page=4",
  );
  expect(cellar.textContent).toContain("Grade not clear");
  expect(screen.getByText("Not read:").parentElement?.textContent).toContain("pages 2, 3 (no text");
  screen.getByText("Look yourself at page 9:");
  screen.getByText(/Allow pictures and read it again/);
  screen.getByText(/no technical advice/);
});

it("sends pictures only when the user ticks the box", async () => {
  const { user, asked } = show([{ reading: null }]);
  const read = await screen.findByRole("button", { name: "Let the model read it" });
  await vi.waitFor(() => {
    expect(read).toHaveProperty("disabled", false);
  });
  await user.click(read);
  await user.click(screen.getByRole("checkbox"));
  await user.click(read);
  expect(asked).toEqual(['{"has_pictures":false}', '{"has_pictures":true}']);
});
