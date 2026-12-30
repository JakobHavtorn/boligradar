import { Activity } from "lucide-react";

import { SidebarItem } from "./SidebarItem";
import { texts } from "./texts";
import { isBusy, useWork } from "./work";

/** Opens the list of all that runs, and says how many things run now. */
export function ActivityButton({ onOpen }: { onOpen: () => void }) {
  const { data: jobs } = useWork();
  const running = jobs?.reduce((sum, job) => sum + job.items.length, 0) ?? 0;
  return (
    <SidebarItem
      icon={isBusy(jobs) ? <i className="talk-sign answering" /> : <Activity />}
      name={texts().sidebar.activity(running)}
      onClick={onOpen}
    />
  );
}
