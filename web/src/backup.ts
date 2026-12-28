import { useQuery } from "@tanstack/react-query";

import { send } from "./api";

export interface Backup {
  last_made: string | null;
  /** Why the last try failed. */
  problem: string | null;
  /** Whether changes of more than a week have no backup. */
  is_late: boolean;
  has_second: boolean;
  second_made: string | null;
  second_problem: string | null;
  second_is_late: boolean;
}

const QUARTER = 900_000;

export const useBackup = () =>
  useQuery({
    queryKey: ["backup"],
    queryFn: () => send<Backup>("/api/backup"),
    refetchInterval: QUARTER,
  });
