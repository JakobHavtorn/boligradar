import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import type { Sentence } from "./api";
import { send } from "./api";

/** Something that the user downloads to this computer once. */
export interface DownloadState<Installed> {
  installed: Installed | null;
  /** In bytes. `total` is 0 until it is known. `null` when no download runs. */
  download: { done: number; total: number } | null;
  /** Why the last download failed, as a sentence of the server. */
  problem: Sentence | null;
}

const POLL_EVERY = 500;

/** The state of a download. While it runs, it asks again. */
export function useDownload<State extends DownloadState<unknown>>(name: string) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: [name],
    queryFn: () => send<State>(`/api/${name}`),
    refetchInterval: ({ state }) => (state.data?.download ? POLL_EVERY : false),
  });
  const change = useMutation({
    mutationFn: (method: "POST" | "DELETE") => send<State>(`/api/${name}/download`, method),
    onSuccess: (state) => {
      client.setQueryData([name], state);
    },
  });
  return {
    state: query.data,
    error: query.error ?? change.error,
    download: () => {
      change.mutate("POST");
    },
    stop: () => {
      change.mutate("DELETE");
    },
  };
}
