# 01: Keep backups of the user's data

**What to build:** Boligradar keeps copies of its database by itself, and the user can go back to one.

**Blocked by:** nothing

**Status:** ready-for-agent. The user wants this first, before `m8-02` and `m5-20`. When the open PRs of milestones 3 to 6 are not merged yet, build it on `main`, so that it protects the user when their migrations run

Nothing makes a copy today. Homes can be collected again. Searches, ratings, notes, corrections, pasted sales, labels and conversations cannot, and neither can old prices: a listing shows only its present price. `Database._migrate` changes the file at start. Each migration is one transaction, so a failed one leaves the file as it was. But a migration that works and does the wrong thing cannot be undone.

When:

- [ ] Before the first migration of a start, when there is something to migrate and the file has data. When the copy fails, no migration runs, and the program says why
- [ ] At most once a day while the tool runs, when the database has changed. It never delays the start or a collection
- [ ] When the user runs `boligradar backup`

How:

- [ ] The copy uses the backup function of SQLite, because the database uses WAL and a plain copy of the file can miss the newest changes
- [ ] The copy is written under another name, checked with `PRAGMA integrity_check`, and then renamed. A half copy never looks like a backup
- [ ] The copies lie in `backups` in the data folder. Each name has the time and the version of the database. Only the user of the computer can read them
- [ ] It keeps the copies of the last 14 days and the last 5 from before a migration, and deletes older ones. When the disk is nearly full, it makes none and says so
- [ ] `settings.toml` and the documents that the user added are in the backup too. A document that has not changed is not stored twice
- [ ] The map, the roads and the small copies of photos are left out, because one can download them again. So are the keys, and the backup says that they are missing

A second place:

- [ ] The settings can name a second folder, such as a folder that iCloud keeps or an external disk. It is off until then, and the settings say that the copy has budgets, places, notes and documents
- [ ] When the folder is not there, the tool goes on, and the page says since when no copy has been made

Going back:

- [ ] `boligradar restore` lists the copies with time, size, and the number of searches and rated homes. The user picks one
- [ ] Before it goes back, it makes a copy of the present state. It refuses while the tool runs
- [ ] A copy from an older version is migrated at the next start, as always. A copy from a newer version is refused with a reason
- [ ] The page shows when the last copy was made, and warns when it is more than 7 days old although the tool has run

- [ ] A test migrates a filled database, goes back, and finds the searches, ratings, notes and old prices again
- [ ] `--demo` and the tests never touch the backups of the user
- [ ] `README.md` tells about the backups, and how to go back
