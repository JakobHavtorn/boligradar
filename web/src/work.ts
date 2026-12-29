import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { Area } from "./collection";

/** One thing that goes on now. */
export interface WorkItem {
  home: number | null;
  street: string | null;
  document: number | null;
  /** Of the document. */
  name: string | null;
  source: string | null;
  area: Area | null;
  /** Pages, homes or bytes. `total` is 0 while nobody knows it. */
  done: number;
  total: number;
}

export interface Job {
  kind: "collecting" | "registers" | "plans" | "homes" | "documents" | "questions" | "map" | "roads";
  /** Empty while the job only waits. */
  items: WorkItem[];
  waiting: number;
  /** Why it does not go on, or what went wrong last. */
  reason: string | null;
  until: string | null;
}

const WORK = ["work"];
const [OPEN, BUSY, CALM] = [1_000, 4_000, 15_000];

export const isBusy = (jobs: Job[] | undefined) => jobs?.some((job) => job.items.length > 0) ?? false;

/** What the tool does in the background. It asks more often while the list is open. */
export const useWork = ({ isOpen = false } = {}) =>
  useQuery({
    queryKey: WORK,
    queryFn: () => send<Job[]>("/api/work"),
    refetchInterval: ({ state }) => (isOpen ? OPEN : isBusy(state.data) ? BUSY : CALM),
  });

/** Where a DELETE stops this item, or null when it cannot be stopped here. */
export function stopPath({ kind }: Job, { home, document }: WorkItem): string | null {
  switch (kind) {
    case "plans":
      return "/api/local-plans";
    case "homes":
      return `/api/homes/${home}/reading`;
    case "documents":
      return `/api/documents/${document}/reading`;
    case "map":
    case "roads":
      return `/api/${kind}/download`;
    default:
      return null;
  }
}

export function useStop() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (path: string) => send(path, "DELETE"),
    onSettled: () => client.invalidateQueries(),
  });
}
