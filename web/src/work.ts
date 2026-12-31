import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { ItemView, JobView } from "./server";

/** One thing that goes on now. */
export type WorkItem = ItemView;

export type Job = JobView;

export const WORK = ["work"];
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
