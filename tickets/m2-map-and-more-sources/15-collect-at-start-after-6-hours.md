# 15: Collect at start after 6 hours

**What to build:** When the tool starts, it collects each region whose last complete run is more than 6 hours old. Today the limit is a day.

**Blocked by:** nothing

**Status:** ready-for-agent

The user wants fresh homes when the tool starts in the morning and again in the evening, and wants no daily schedule. The limit is `MAX_AGE` in `src/boligradar/app/collector.py`, and only `Collector.collect_due` uses it.

- [ ] A region is collected at start when its last complete run is more than 6 hours old, and not when it is less
- [ ] A new region, a new home type and "Collect now" work as before
- [ ] The rules for collecting stay the same. A second run on one day still opens only listings that are new or changed
- [ ] `test_the_start_collects_data_that_is_more_than_a_day_old` gets a new name and tests just below and just above 6 hours
- [ ] `README.md` ("Start") and `SPEC.md` ("Searches") say 6 hours in place of a day

Not in this ticket:

- **A tool that keeps running:** "at start" means when `serve` starts, not when somebody opens the page. A tool that runs for days collects only when the user presses the button.
- **A schedule:** alerts (milestone 7) need collecting without a start. That milestone decides how.
