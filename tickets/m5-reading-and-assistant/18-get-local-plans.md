# 18: Find out how to get local plans without a person

**What to build:** A written answer: is there a permitted way for the tool to get the document of a local plan by itself?

**Blocked by:** nothing

**Status:** ready-for-agent

The register gives the link to the document (m3-05) and some numbers of the plan (ticket 07). A person must open the link and add the PDF file, because `robots.txt` of `dokument.plandata.dk` refuses all programs (ticket 09). The rules about roofs, fences, carports and all-year living stand only in the document.

The rules for collecting in the spec hold here too. We do not work around `robots.txt`, a refusal or a bot check.

Ways to look at:

- [ ] **Plandata itself:** what `robots.txt` and the terms say today, and whether an official service or download gives the documents. Is a file that the user asks for with a click a robot in their sense?
- [ ] **Ask the authority:** whether Plan- og Landdistriktsstyrelsen permits a slow program that gets one plan for one home. This ticket has a draft of the question. Only the user sends it
- [ ] **More data in the register:** which rules other layers and fields of Plandata have, so that the document is needed less often
- [ ] **The municipality:** whether municipalities publish the same plans on their own sites, with which terms, and whether one method covers many of them
- [ ] **Fewer steps by hand:** when no permitted way exists, the shortest path for a person, such as a watched folder or dropping the file on the page

For each way:

- [ ] What the terms and `robots.txt` say, with the link and the day we read them
- [ ] How many plans it covers. We try it on at least 10 public plans from different municipalities, only where programs are permitted
- [ ] How we know that the document is the plan in force for the home, and not a proposal or a cancelled plan
- [ ] The work to build it, and what breaks when the site changes

The result:

- [ ] The answers and a recommendation stand in this ticket
- [ ] A new ticket builds the chosen way, or this ticket says why none is good enough
- [ ] A plan that the tool gets by itself does not go to a model by itself. Consent and the daily limit hold as before
