# 23: A fast list while homes come in

**What to build:** The list of homes answers quickly while Boligradar collects. Now one request can take seconds on a slow computer, and the browser tests on GitHub fail because of it.

**Blocked by:** None

**Status:** done

- [x] After a change, the server builds only the homes whose stored rows differ
- [x] The database has an index for the areas of a listing
- [x] GitHub keeps the recording of a browser test that failed, for 14 days

Found while building:

- A collection stores about 5,400 answers for 900 invented homes, each in a transaction of its own. After each one, the next request built all homes again. In a program that is busy, that costs several times more than alone.
- The slowest read of all homes fell from about 2,070 to 370 ms on slow cores, and from 300 to 85 ms at normal speed.
- `synchronous = NORMAL` in SQLite made no difference.
- The first list after a change of the loan terms still needs one call to the loan calculator: about 0.4 s, and 1.2 s on slow cores.
- We do not know yet why the test of a question about a home once got no answer in 30 seconds. The recording must show it when it happens again.
