# 19: Find out how to get condition reports with less work

**What to build:** A written answer: how can the condition report and the electrical report of a home get into the tool, with as few steps for a person as possible?

**Blocked by:** nothing

**Status:** done

Ticket 08 reads a report that a person downloads and adds as a PDF file. The PRD leaves out "condition reports that code downloads".

## Answer

That stays out: code downloads no reports. The user gets the report from the estate agent, and the tool makes the steps around it short. Ticket 21 describes this, and the user has not chosen it yet.

1. The page of a home opens the page of the agent, or an email to the agent that is already written. The user sends it.
2. The tool watches one folder that the user chooses. It suggests which home a new report belongs to, and the user confirms.

This works for every agent and needs no code per site.

## What we found on 28 December 2026

We read 17 public pages, and no agent had 3 homes. We sent no form and opened no report. We saw the text of the pages, so "not seen" does not mean "not there".

| Agent | Homes | Reports |
|---|---|---|
| home, Nybolig, Estate, danbolig, Byens Bolig | 1 or 2 each | A button for the sales material. What it opens: not seen |
| LokalBolig | 2 | A button for documents. The host of the files refuses programs |
| Bjørn & Byskov, Gravelstone, &Living | 1 each | A form with name, email and phone. The first two send the material by email |
| Lilienhoff | 1 | Open links to both reports. The host of the files refuses programs |
| Nonbo & Eland | 1 | An open link to the sales document only. The host of the files refuses programs |
| RealMæglerne | 2 | One page had links to both reports, probably meant for people who filled in its form. `robots.txt` of the site excludes PDF files |
| Lokalt Liebhaveri | 1, sold | Not seen |
| EDC | 0 | Not looked at, because of its terms |

- **The register:** [boligejer.dk](https://boligejer.dk/tilstandsrapporter-huseftersynsordningen) says that only the owner, signed in, can see the reports. We found no access for buyers or programs in [regulation 1587 of 2020](https://www.retsinformation.dk/eli/lta/2020/1587/pdf). We could not confirm that this is the version in force.
- **The duties of the agent:** the purchase agreement must say whether the buyer got both reports ([regulation 1413 of 2023](https://www.retsinformation.dk/api/pdf/240540), § 21). We found no rule there that gives a buyer the reports earlier.
- **Which home:** page 1 of the [official example](https://dev.sik.dk/sites/default/files/2020-08/tilstandsrapport_eksempel_oktober_2020.pdf) has the address, the period in which the report is valid, its number and the parcel. It has no case number of the agent. We could not read an example of the electrical report.
- **Which one is newest:** the one whose period starts last. A renewed report replaces the old one.
- **A mail folder:** possible, but the tool would need access to a mailbox. Saving the file in the watched folder is simpler and more private.
- **The import button:** a button in the bookmarks normally cannot run in the PDF viewer of a browser, so it would need a browser extension. Not tested. The watched folder gives nearly the same.

## Still unknown

- What the buttons open, and whether an email has files or links that expire. The user can find out by asking for the reports of one home at a few agents.
- Whether real reports have text that code can read, above all the electrical ones. One real report of each kind settles it.
