# 20: Fetch the local plan of a home

**What to build:** The tool gets the document of the local plan by itself, and adds it to the home like a file that the user added.

**Blocked by:** m5-09, m5-18

**Status:** done, apart from the last point. It needs the user's computer and the permission

`robots.txt` of `dokument.plandata.dk` refuses all programs. The user reported on 28 December 2026 that the authorities allow a slow program. Ticket 18 has the reasons.

The permission:

- The user keeps the record of the permission outside this repository. It is not copied here
- [x] One request at a time, with at least 10 seconds between two. Each pause adds a random extra of 0 to 3 seconds, so that the requests have no fixed beat. The extra never makes a pause shorter than 10 seconds, and a test proves it
- [x] It is not clear that the permission holds for other people who run this public tool. So the source is off by default, and the page says that each user needs a permission

The exception:

- [x] Only `dokument.plandata.dk` is exempt from `robots.txt`, by name, in one place in the code. A test proves that every other site is still asked and obeyed
- [x] The user agent has the repository URL, as everywhere. A 403, a 429 or a bot check stops the source, and the page says so
- [x] The spec says it under "Rules for collecting" and "Sources with restrictions"

Fetching:

- [x] Only the adopted plans at a home that fits the hard limits of a search. Never all plans of an area
- [x] Only links from the register, only `https`, only this host, also after a redirect
- [x] One document serves all homes in the same plan, and is fetched once. It is fetched again only when the link in the register changes
- [x] A file that is too large, or is no PDF, is refused with a reason
- [x] It runs after a collection and never delays one. The user sees the progress and can stop it
- [x] When it fails, the page still has the link and the way to add the file by hand

Afterwards:

- [x] The page says that the tool fetched the file, and when. A file that the user added stays, and counts first
- [x] A fetched plan does not go to a model by itself. Consent and the daily limit hold as before
- [x] Tests use an invented server and invented files
- [ ] Somebody has fetched the plans of about 10 real homes with the slow pace, and written here how many worked and how many have no text

## Notes

- **The switch** is `[sources."dokument.plandata.dk"]` in `settings.toml`. `--demo` follows it too, with invented plans.
- **"Counts first"** means that the user's own file stands first in the list of documents, and so in what the assistant gets.
- **One file for many homes:** each home has a document of its own, because the model reads the rules for the part of the plan where the home lies. The files are links to one file, so they take no more space.
- **A removed plan stays away.** A home gets each link only once.
- **When the link in the register changes,** the home gets the new document, and the old fetched one goes with what a model read in it. A file of the user stays.
- **A fault of one file** (404, too large, no PDF) is noted, and the others go on. A site that does not answer rests for an hour. A refusal stops all until the user presses "Try the plans again", or starts the program again.
- **For the last point:** `GET /api/local-plans` counts the fetched plans (`fetched`), those that are only pictures (`without_text`), and those that failed.
