# 20: Fetch the local plan of a home

**What to build:** The tool gets the document of the local plan by itself, and adds it to the home like a file that the user added.

**Blocked by:** m5-09, m5-18

**Status:** ready-for-agent, after the review comments on the open PRs of milestones 4 to 6 are handled. The user chose to wait, because the fixes can change the code below

`robots.txt` of `dokument.plandata.dk` refuses all programs. The user reported on 28 December 2026 that the authorities allow a slow program. Ticket 18 has the reasons.

The permission:

- The user keeps the record of the permission outside this repository. It is not copied here
- [ ] One request at a time, with at least 10 seconds between two. Each pause adds a random extra of 0 to 5 seconds, so that the requests have no fixed beat. The extra never makes a pause shorter than 10 seconds, and a test proves it
- [ ] It is not clear that the permission holds for other people who run this public tool. So the source is off by default, and the page says that each user needs a permission

The exception:

- [ ] Only `dokument.plandata.dk` is exempt from `robots.txt`, by name, in one place in the code. A test proves that every other site is still asked and obeyed
- [ ] The user agent has the repository URL, as everywhere. A 403, a 429 or a bot check stops the source, and the page says so
- [ ] The spec says it under "Rules for collecting" and "Sources with restrictions"

Fetching:

- [ ] Only the adopted plans at a home that fits the hard limits of a search. Never all plans of an area
- [ ] Only links from the register, only `https`, only this host, also after a redirect
- [ ] One document serves all homes in the same plan, and is fetched once. It is fetched again only when the link in the register changes
- [ ] A file that is too large, or is no PDF, is refused with a reason
- [ ] It runs after a collection and never delays one. The user sees the progress and can stop it
- [ ] When it fails, the page still has the link and the way to add the file by hand

Afterwards:

- [ ] The page says that the tool fetched the file, and when. A file that the user added stays, and counts first
- [ ] A fetched plan does not go to a model by itself. Consent and the daily limit hold as before
- [ ] Tests use an invented server and invented files
- [ ] Somebody has fetched the plans of about 10 real homes with the slow pace, and written here how many worked and how many have no text
