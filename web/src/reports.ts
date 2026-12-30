import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";

/** What code read on page 1 of a file in the watched folder. */
export interface ReportSuggestion {
  kind: "condition" | "electrical" | null;
  /** The homes whose address or parcel page 1 names, the best first. */
  homes: number[];
  period_start: string | null;
  period_end: string | null;
  /** Why code could not read the file. */
  problem: string | null;
}

export interface WaitingFile {
  id: number;
  name: string;
  found: string;
  suggestion: ReportSuggestion;
}

export interface HomeChoice {
  id: number;
  street: string;
  postcode: string;
  is_apartment: boolean;
}

export interface Waiting {
  files: WaitingFile[];
  homes: HomeChoice[];
  /** Why the server cannot look in the folder. */
  problem: string | null;
}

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
