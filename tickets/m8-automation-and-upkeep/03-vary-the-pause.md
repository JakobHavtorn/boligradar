# 03: Vary the pause between requests

**What to build:** The pause between two requests to a listing source differs a little each time, in place of exactly 3 seconds.

**Blocked by:** m6-03, because the open PRs of milestones 3 to 6 change the same code

**Status:** ready-for-agent

All listing sources use `PoliteClient` in `src/boligradar/sources/polite.py`, with a fixed `PAUSE_SECONDS = 3.0`. So this is one change in one place. The user chose a normal distribution around 3 seconds.

- [ ] Each pause comes from a normal distribution with a mean of 3 seconds and a standard deviation of 0.5 seconds
- [ ] A normal distribution has no lower limit, so a pause below 1 second is drawn again, and so is one above 5 seconds. The mean stays 3 seconds, and a run takes as long as before
- [ ] The rules for collecting stay the same: one request at a time per source, `robots.txt`, the user agent with the repository URL, and a stop on a refusal
- [ ] A test gives the client its own source of random numbers, so that the result is the same each time. It proves the limits
- [ ] The spec says under "Rules for collecting" that the pause varies around 3 seconds

Ticket `m5-20` has its own, slower pause: at least 10 seconds, plus 0 to 3 seconds.
