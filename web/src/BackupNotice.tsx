import { useBackup } from "./backup";
import { formatMoment } from "./format";
import { texts } from "./texts";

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
  const said = texts().sidebar;
  return (
    <small className="last">
      {backup.last_made ? said.lastBackup(formatMoment(backup.last_made)) : said.noBackup}
      {backup.has_second &&
        (backup.second_made ? said.secondBackup(formatMoment(backup.second_made)) : said.noSecondBackup)}
    </small>
  );
}
