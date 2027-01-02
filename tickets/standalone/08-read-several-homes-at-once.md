# 08: Read several homes at once

**What to build:** The model reads several homes at the same time. Each source still sees one request at a time, with the pause.

**Blocked by:** standalone-04

**Status:** ready-for-agent

## Why

A reading of one home takes minutes: the photos of the home come from the site of its agent, one request at a time with the pause of the rules (46 photos are about 2.3 minutes), and then the model reads the home (tens of seconds). The queue reads one home at a time, so parts that could work at the same time wait for each other. With the unified task of standalone-04 every home is read again, and at one home at a time the wave takes about two weeks.

The rules for collecting ask for one request at a time **per source** (SPEC, "Rules for collecting", point 3). They never ask that the whole tool does one thing at a time. So two sources can serve two homes at once, each with its own stream of one-at-a-time requests, and the model can read one home while another downloads its photos.

## Design

- **One queue per source.** Each source keeps its polite client: one request at a time, the varying pause, stop on 403/429 and the bot check. Nothing about how a source is asked changes.
- **A pool of homes.** The reader takes up to N homes at a time (start with 3). The choice of homes stays as it is: the best scores of all searches first, the daily cap counts as before. A home enters the pool when its turn comes and leaves when its reading is stored.
- **The parts of one home still follow each other:** the photos of a home download before its model call, as today. Homes overlap: while the model reads one home, the photos of the next download, and two homes of two sources fetch at the same time.
- **One source, one home at a time.** The pool never fetches photos of two homes of the same source at once: a source's queue serves its homes one at a time, in turn.
- The settings get a number for how many homes the model may read at the same time (default 3), beside the other settings of the model, with a comment. The daily cap and the button for "as many again" stay as they are.
- A failure of one home does not stop the others: the problem is stored as today and the place in the pool frees.
- The page and the terminal say what runs: the activity list names the homes that are being read, as today.

## Acceptance criteria

- [ ] The rules hold: a test proves that two homes of one source never fetch at the same time, and that two homes of two sources can
- [ ] Up to N homes move through the pipeline at once: while the model reads one, the photos of another download
- [ ] The daily cap, the order of homes (best scores first) and the button for "as many again" work as before
- [ ] A failed home does not block the pool; its problem is stored as today
- [ ] The setting stands in settings.toml with a comment, and the page offers it where the model's settings are
- [ ] Every other behaviour of the reading of standalone-04 is unchanged: the evidence checks, the sizes of the photos, the retries
- [ ] Tests use invented homes, invented sources and the invented model; the tests of the pace (one at a time, the pause) stay and pass
- [ ] The spec ("Rules for collecting" and the sections about the model) records the pool, with the reason that the pause is per source
