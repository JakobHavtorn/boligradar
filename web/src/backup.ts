import { useQuery } from "@tanstack/react-query";

import { send } from "./api";
import type { BackupView } from "./server";

export type Backup = BackupView;

const QUARTER = 900_000;

export const useBackup = () =>
  useQuery({
    queryKey: ["backup"],
    queryFn: () => send<Backup>("/api/backup"),
    refetchInterval: QUARTER,
  });
