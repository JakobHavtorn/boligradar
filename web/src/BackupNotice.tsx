import { useBackup } from "./backup";
import { formatMoment } from "./format";
import { texts, write } from "./texts";

/** Warns when the user's changes have no backup. */
export function BackupNotice() {
  const { data: backup } = useBackup();
  if (!backup?.is_late && !backup?.second_is_late) return null;
  const { is_late: isLate, last_made: last, second_made: second } = backup;
  const since = isLate ? last : second;
  const said = texts().windows.backup;
  return (
    <section className="alert key-notice" aria-label={said.name}>
      <p role="alert">
        <b>{isLate ? said.late : said.second}</b> {since ? said.last(formatMoment(since)) : said.none}
      </p>
      {(() => {
        const problem = isLate ? backup.problem : backup.second_problem;
        return problem ? <small>{write(problem)}</small> : null;
      })()}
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
