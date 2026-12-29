# 01: Keep backups of the user's data

**What to build:** Boligradar keeps copies of its database by itself, and the user can go back to one.

**Blocked by:** nothing

**Status:** done

Nothing makes a copy today. Homes can be collected again. Searches, ratings, notes, corrections, pasted sales, labels and conversations cannot, and neither can old prices: a listing shows only its present price. `Database._migrate` changes the file at start. Each migration is one transaction, so a failed one leaves the file as it was. But a migration that works and does the wrong thing cannot be undone.

When:

- [x] Before the first migration of a start, when there is something to migrate and the file has data. When the copy fails, no migration runs, and the program says why
- [x] At most once a day while the tool runs, when the database has changed. It never delays the start or a collection
- [x] When the user runs `boligradar backup`

How:

- [x] The copy uses the backup function of SQLite, because the database uses WAL and a plain copy of the file can miss the newest changes
- [x] The copy is written under another name, checked with `PRAGMA integrity_check`, and then renamed. A half copy never looks like a backup
- [x] The copies lie in `backups` in the data folder. Each name has the time and the version of the database. Only the user of the computer can read them
- [x] It keeps the copies of the last 14 days that have one, and the last 5 from before a migration or a restore, and deletes older ones. When the disk is nearly full, it makes none and says so
- [x] `settings.toml` and the documents that the user added are in the backup too. A document that has not changed is not stored twice
- [x] The map, the roads and the small copies of photos are left out, because one can download them again. So are the keys, and the backup says that they are missing

A second place:

- [x] The settings can name a second folder, such as a folder that iCloud keeps or an external disk. It is off until then, and the settings say that the copy has budgets, places, notes and documents
- [x] When the folder is not there, the tool goes on, and the page says since when no copy has been made

Going back:

- [x] `boligradar restore` lists the copies with time, size, and the number of searches and rated homes. The user picks one
- [x] Before it goes back, it makes a copy of the present state. It refuses while the tool runs
- [x] A copy from an older version is migrated at the next start, as always. A copy from a newer version is refused with a reason
- [x] The page shows when the last copy was made, and warns when changes of more than 7 days have none

- [x] A test migrates a filled database, goes back, and finds the searches, ratings, notes and old prices again
- [x] The tests never touch the backups of the user. `--demo` makes no daily copy. It does make one before a migration, because it can open the user's own database
- [x] `README.md` tells about the backups, and how to go back

## Notes

- **14 days with a copy, not 14 days in a row:** otherwise a month without the tool would delete all copies but one.
- **Documents:** `main` has none yet (`m5-08`). The backup takes all files in the folder `documents`, which is where that ticket stores them. Each file is stored once for all copies, under the hash of its content.
- **An older program that runs** does not hold the new lock. So `restore` cannot see it, and the user must stop it.
- **For the open PRs:** `Database._migrate` makes the copy itself, so their migrations are covered without a change. Files in the data folder that come later must be added in `app/backup.py`, when one cannot get them again.
