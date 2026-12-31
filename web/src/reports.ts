import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { Waiting } from "./server";

export type { HomeChoice, ReportSuggestion, Waiting, WaitingFile } from "./server";

const FOLDER = ["reports", "folder"];
const WAITING = ["reports", "waiting"];
const MINUTE = 60_000;

export const useReportFolder = () =>
  useQuery({ queryKey: FOLDER, queryFn: () => send<{ path: string | null }>("/api/reports/folder") });

/** The files that wait. Asking reads the new files of the folder, so it asks each minute and on return. */
export const useWaitingReports = () =>
  useQuery({
    queryKey: WAITING,
    queryFn: () => send<Waiting>("/api/reports/waiting"),
    refetchInterval: MINUTE,
  });

export function useReportChanges() {
  const client = useQueryClient();
  const settle = () => {
    void client.invalidateQueries({ queryKey: ["reports"] });
    void client.invalidateQueries({ queryKey: ["house"] });
  };
  return {
    watch: useMutation({
      mutationFn: (path: string | null) =>
        send<{ path: string | null }>("/api/reports/folder", "PUT", { path }),
      onSuccess: settle,
    }),
    confirm: useMutation({
      mutationFn: ({ id, ...body }: { id: number; home_id: number; kind: string; part: string | null }) =>
        send<number>(`/api/reports/waiting/${id}`, "POST", body),
      onSuccess: settle,
    }),
    ignore: useMutation({
      mutationFn: (id: number) => send<null>(`/api/reports/waiting/${id}`, "DELETE"),
      onSuccess: settle,
    }),
  };
}
