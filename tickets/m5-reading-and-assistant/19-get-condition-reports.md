# 19: Find out how to get condition reports with less work

**What to build:** A written answer: how can the condition report and the electrical report of a home get into the tool, with as few steps for a person as possible?

**Blocked by:** nothing

**Status:** ready-for-agent

Ticket 08 reads a report that a person downloads and adds as a PDF file. The PRD leaves out "condition reports that code downloads". This ticket looks at whether that must stay so.

Known on 28 December 2026: there is no open register to ask. [Boligejer.dk](https://boligejer.dk/tilstandsrapporter-huseftersynsordningen) says that only the owner, signed in, can see the reports of a property. That page was last updated in September 2022. So a buyer gets the report from the estate agent.

The rules for collecting in the spec hold here too. We do not work around `robots.txt`, a sign-in, a refusal or a bot check.

Ways to look at:

- [ ] **The pages of the agents:** for each agent that we read, does the page of a home link to the reports, openly or after a form? What do its terms and `robots.txt` say about the files?
- [ ] **Asking the agent:** when the reports come only on request, can the tool prepare the request, so that the user sends it with one click? The tool sends nothing by itself
- [ ] **What arrives by email:** can the tool take the reports from a mail folder or a watched folder that the user chooses, and connect each one to its home by address?
- [ ] **The import button:** can the button from the spec ("Small agents") also send an open document from the browser?
- [ ] **The official register:** does Sikkerhedsstyrelsen give access to a buyer or a program in any way? Is the rule of 2022 still in force?

For each way:

- [ ] How many homes it covers. We look at the public pages of at least 3 homes of each agent, only where programs are permitted
- [ ] The steps that are left for the user
- [ ] How we know that the report belongs to the home, and that it is the newest one
- [ ] The work to build it, and what breaks when a site changes

Privacy:

- [ ] A report names people. It stays on the computer of the user, and never in this repository
- [ ] A report that arrives by itself does not go to a model by itself. Consent and the daily limit hold as before

The result:

- [ ] The answers and a recommendation stand in this ticket
- [ ] A new ticket builds the chosen way, and the PRD says what changed in its scope
