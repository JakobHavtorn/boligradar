# 01: Keep what we can read

**What to build:** A reader returns the facts that it found and the problems that it met. A changed part of a page costs only the facts in that part. An unreadable home in a result list costs only that home.

**Blocked by:** m1-10

**Status:** done

This comes before the second source, so that every new reader works this way. The rules are in the spec, under "Reading a page".

What happens today:

- `parse_listing` in `sources/danbolig.py` raises `PageChanged` for one missing part, and `collect.py` then stores nothing from the page.
- `parse_search` raises for one home without, for example, a postcode. That stops the collection of the whole region.

Reading a listing page:

- [x] `ListingDetails` holds the facts and a list of problems. Each problem names the part that looks changed
- [x] When the economy table looks renamed, the build year, the plot size and the text are still stored
- [x] A part that the page leaves out gives no problem
- [x] A page that is not a listing page, or that shows another home, is rejected. Three rejected pages in a row still stop the run
- [x] A page with problems is read again when its listing changes, or when the reader has a new version. It is not read again in every run

Reading a result list:

- [x] A home that cannot be read is skipped, and the rest of the region is collected
- [x] A skipped home that we already know is not marked as "gone". When a skipped entry has no readable ID, the run marks no home as "gone"
- [x] When no home in a result list can be read, the run fails

On the page:

- [x] The warning of a collection names the changed parts and how many homes each affects
- [x] An unknown value in a changed part says "could not be read", and not "not found"

Not in this ticket: storing the values of each source separately, which belongs to combining listings, and the check for facts that suddenly disappear.
