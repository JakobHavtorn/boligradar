import type { Page } from "@playwright/test";

/**
 * Adds a field to the search through the picker of the editor: open it, narrow the list to the field by its
 * name or by words of its help, and take the one that the arrows mark.
 */
export async function addField(page: Page, label: string, name: string) {
  await page.getByRole("button", { name: `${label}…` }).click();
  const box = page.getByRole("combobox", { name: label });
  await box.fill(name);
  await box.press("Enter");
}
