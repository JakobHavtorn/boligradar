# 22: Faults that the review of #123 to #137 found

**What to build:** Fix the faults that a review of the whole stack found, before it merges.

**Blocked by:** m5-28

**Status:** done

- [x] A report that a newer one replaces gives no "Serious remarks"
- [x] A report that the user adds on the page of a home has its period too, and one without a period is not replaced by an older one
- [x] "Read aloud" on a second answer goes on while the first one stops
- [x] The report folder says why Boligradar cannot read it. Two tabs can ask at once. A file that changes while it waits shows once
- [x] `serve` says that the port is taken, also when a program that is no web server has it
- [x] A private school with the name of the town is not the school of the district. When two schools fit, the trip is unknown
- [x] A table with homes of two searches names both
- [x] The log of autostart has the faults of the server and the crash of a thread. It holds the type of a fault, but not its message, which can name an address
- [x] A check for due regions asks only the sources that are due, also after a restart
- [x] The server learns the language of the browser before the user chooses one
- [x] The page lists each stream within 100 m. Pieces that touch count as one
- [x] "Activity", "Conversations", "All searches" and the time of the backup are in both languages

Found while building:

- A report that the user added before this change has no period, so it counts from the day that it was added.
- The streams of a home that was checked before stay as they are until the next check.
- The windows of the page are still in English. Ticket m8-17 has them.
