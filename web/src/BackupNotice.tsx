import { useBackup } from "./backup";
import { formatMoment } from "./format";

/** Warns when the user's changes have no backup. */
export function BackupNotice() {
  const { data: backup } = useBackup();
  if (!backup?.is_late && !backup?.second_is_late) return null;
  const { is_late: isLate, last_made: last, second_made: second } = backup;
  const since = isLate ? last : second;
  return (
    <section className="alert key-notice" aria-label="Backup">
      <p role="alert">
        <b>{isLate ? "Your data has no new backup." : "The second folder has no new backup."}</b>{" "}
        {since ? `The last one is from ${formatMoment(since)}.` : "There is none yet."}
      </p>
      <small>{(isLate ? backup.problem : null) ?? backup.second_problem}</small>
    </section>
  );
}

/** Says when the last backup was made. */
export function BackupTime() {
  const { data: backup } = useBackup();
  if (!backup) return <span className="last" />;
  return (
    <small className="last">
      {backup.last_made ? `Last backup: ${formatMoment(backup.last_made)}` : "No backup yet"}
      {backup.has_second &&
        (backup.second_made
          ? `, in the second folder: ${formatMoment(backup.second_made)}`
          : ", and none in the second folder")}
    </small>
  );
}
