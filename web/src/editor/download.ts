import type { Search } from "../api";

/** Saves a search as a file that "Import" reads. */
export function downloadSearch(search: Search) {
  const file = new Blob([JSON.stringify(search, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(file);
  link.download = `${search.name.replace(/[^\p{L}\p{N} _-]/gu, "")}.boligradar.json`;
  link.click();
  URL.revokeObjectURL(link.href);
}
