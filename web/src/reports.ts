import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { Sentence, Waiting } from "./server";

export type { HomeChoice, ReportSuggestion, Waiting, WaitingFile } from "./server";

const FOLDER = ["reports", "folder"];
const WAITING = ["reports", "waiting"];
const MINUTE = 60_000;

export type ReportFolder = {
  path: string | null;
  default: string;
  can_choose: boolean;
  note?: Sentence | null;
};

export const useReportFolder = () =>
  useQuery({ queryKey: FOLDER, queryFn: () => send<ReportFolder>("/api/reports/folder") });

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
      mutationFn: (path: string | null) => send<ReportFolder>("/api/reports/folder", "PUT", { path }),
      onSuccess: settle,
    }),
    choose: useMutation({
      /** Opens the folder window of the system and waits for the user, at most 5 minutes. */
      mutationFn: () => send<ReportFolder>("/api/reports/folder/choose", "POST"),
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
