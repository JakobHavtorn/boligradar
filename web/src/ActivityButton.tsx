import { Activity } from "lucide-react";

import { SidebarItem } from "./SidebarItem";
import { isBusy, useWork } from "./work";

/** Opens the list of all that runs, and says how many things run now. */
export function ActivityButton({ onOpen }: { onOpen: () => void }) {
  const { data: jobs } = useWork();
  const running = jobs?.reduce((sum, job) => sum + job.items.length, 0) ?? 0;
  const name = isBusy(jobs) ? `Activity: ${running} running` : "Activity";
  return (
    <SidebarItem
      icon={isBusy(jobs) ? <i className="talk-sign answering" /> : <Activity />}
      name={name}
      onClick={onOpen}
    />
  );
}
