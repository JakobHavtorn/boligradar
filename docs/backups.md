# Backups

Boligradar keeps copies of your data, and you can go back to any of them.

It keeps copies of your searches, assessments, notes, documents, settings and old prices. It makes one each day that you use it and something has changed, and one before a new version changes the database. They lie in the folder `backups` in your data folder. It keeps the last 14 days with a copy, and the last 5 copies from before a change. The top of the page says when the last one was made.

To make one now, or to go back to one, stop `serve` first for `restore`:

```bash
uv run boligradar backup
uv run boligradar restore                    # shows the list, and asks which one
```

What you had before you went back is kept too, so you can undo it in the same way.

## A second folder

A copy on the same disk does not help when the disk breaks. So name a second folder in `settings.toml`, such as one that iCloud keeps. The copies there have your budgets, notes and documents in them.

```toml
[backup]
second_folder = "~/Library/Mobile Documents/com~apple~CloudDocs"
```

On a new computer, `uv run boligradar restore --from <that folder>` brings your data back. Keys, the map and the roads are in no backup, so add them again. The folder `local-plans` is in no backup either. The documents of your homes are in the backup, and Boligradar gets the others again when it needs them.
