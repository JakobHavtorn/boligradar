# 04: Collect by itself after 6 hours

**What to build:** While the tool runs, it keeps its homes fresh. It collects each region whose last complete run is more than 6 hours old, without a press of the button.

**Blocked by:** m6-03, because the open PRs of milestones 3 to 6 change the same code

**Status:** done

Today the tool checks only when `serve` starts, with a limit of a day (`MAX_AGE` in `src/boligradar/app/collector.py`). A tool that runs for days collects nothing by itself. The user wants the same result with a tool that runs for days and one that starts each time.

When it checks:

- [x] When `serve` starts, as today
- [x] When somebody opens the page, or comes back to its tab
- [x] About every 15 minutes while the tool runs. After the computer has slept, the first check comes soon, and the clock time decides, not the time that the program was awake
- [x] All three use the same check, `Collector.collect_due`. It only reads the local database, and sends requests only when a region is due

What is due:

- [x] A region is due when its last complete run is more than 6 hours old, and not when it is less
- [x] A check never starts a second collection beside one that runs. Several tabs at once start one collection
- [x] A source that refused or failed gets no requests from these checks. It waits for the user, as `collect_new` does today. Its regions do not make the other sources collect again: today `collect_due` calls a region due when any one index is old, so a source that is down would start a new collection at every check
- [x] An index that does not cover a region never makes the region due
- [x] A run that ended without being complete is tried again after 6 hours at the earliest, and not at the next check
- [x] A new region, a new home type and "Collect now" work as before

What stays the same, and what the user sees:

- [x] The rules for collecting: one request at a time per source, the pause, and only listings that are new or changed
- [x] The page shows that a collection runs and when the last one was complete, as today. New homes do not move the list away under the user's hands

  As today: the rows of the list have the identity of the home as their key, so focus stays on its home. The browser's scroll anchoring keeps the rows in view in place when a home arrives above them.
- [x] Reading by the model after a collection keeps its daily limit
- [x] Tests use a clock of their own. They cover just below and just above 6 hours for each of the three moments, a source that is down for a day, and two tabs at once
- [x] `README.md` ("Start") and `SPEC.md` ("Searches") describe the three moments and the 6 hours

Not in this ticket: collecting while the tool does not run. Alerts (milestone 7) need that, and that milestone decides how.
