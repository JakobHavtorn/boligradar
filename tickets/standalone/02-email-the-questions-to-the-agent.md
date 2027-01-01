# 02: Draft an email to the agent with the open questions

**What to build:** Each agent has one contact address, from the "Kontakt" page of its site. Below "Questions for the agent" on the page of a home, a link "Write to the agent" opens an email in the user's own mail program. The email lists the questions that are not answered yet. Boligradar sends nothing.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The household collects questions for the agent: its own, those that the model suggests after a reading, and those of "Prepare a viewing" (m5-14). Today the user copies them into an email by hand, one at a time. The page can draft that email in one press.

## What we have

- `NoteSection.tsx` lists the questions (`Notes.questions`: `text`, `is_answered`). Questions of the model are in Danish. Questions that the user types can be in any language.
- `DocumentSection.tsx` `AskForReports` already drafts a Danish email to the agent with a `mailto:` link: the address and case number of the listing, a greeting, and "Venlig hilsen". The page says: "Boligradar sends nothing."
- `house.listing.case_number` comes from the listings. `house.listing.agent` names the selling agent, such as "Nybolig" or "danbolig".
- `house.listing.email` is the first email link on the agent's own listing page (`stated_email`, migration 0036). We have it for only 213 of 777 listings that we read. The pages of danbolig, LokalBolig and RealMæglerne have none.

## One contact address per agent

Each agent gets one contact address, from the "Kontakt" page of its own site. Both emails use the address of the agent that sells the home. We no longer read an address from each listing.

| Agent | Site |
|---|---|
| home | https://home.dk |
| Nybolig | https://www.nybolig.dk |
| danbolig | https://danbolig.dk |
| EDC | https://www.edc.dk |
| LokalBolig | https://www.lokalbolig.dk |
| Estate | https://www.estate.dk |
| RealMæglerne | https://www.realmaeglerne.dk |
| &Living | https://andliving.dk |
| Bjørn & Byskov | https://bjornbyskov.dk |
| Nonbo & Eland | https://www.nonbo-eland.dk |
| Lokalt Liebhaveri | https://lokaltliebhaveri.dk |
| Lilienhoff | https://www.lilienhoff.dk |
| Byens Bolig | https://www.byens-bolig.dk |
| Gravelstone | https://www.gravelstone.dk |

- Look up each address once, by hand, on the "Kontakt" page. Write it in the code with the page and the date of the check, as `TermsCheck` does for the terms. No program reads these pages.
- Keep only a general address of the business, such as `info@` or `kundeservice@`. Never the address of a person.
- The address belongs to the agent, not to a reader: keep it in one table that `ListingView` reads by the agent's name. An agent without an address has `None`. A new reader adds its agent to the table, and a test checks that each reader's agent is in it.
- Remove `stated_email` from the readers, `email` from `ListingDetails` and from `Listing`. A new migration drops `listings.email`. Bump no `reader_version` for this: the readers lose a field and read nothing new.
- A chain such as Nybolig or danbolig has many shops, and its "Kontakt" address is usually a central one. The subject and the body name the address and the case number, so that the chain can pass the email on to the shop.

## Design

- One function builds the `mailto:` link for both drafts, so that the reports and the questions write the same way. Move it out of `DocumentSection.tsx` to a module of its own, with a test.
- Subject: `Spørgsmål til <street>, <postcode> <city>`, with ` (sag <case number>)` when known.
- Body, in Danish: "Hej", a line that names the home, the open questions as a numbered list in the order of the page, and "Venlig hilsen". The user writes the name in the mail program. Answered questions stay out.
- Without an address of the agent, the link is still there with an empty "To". The note says so, and links to the listing, as "Get the reports" does.
- Without open questions, the link is not there.
- A `mailto:` link can be too long for some mail programs. Beside the link, a "Copy" button puts the subject and body on the clipboard.
- The privacy switch of m5-10 does not matter here: the user sees the email and sends it.

## Acceptance criteria

- [ ] "Write to the agent" below the questions opens a Danish email to the agent of the listing, with the open questions as a numbered list
- [ ] Answered questions are not in the email. Without open questions there is no link
- [ ] Each of the 14 agents has the address of its "Kontakt" page, with the page and the date of the check, or `None` when that page has no address
- [ ] Both emails, for the reports and for the questions, go to the address of the agent that sells the home
- [ ] The readers no longer read an address from a listing, and a new migration drops `listings.email`
- [ ] A test checks that the agent of each reader has an entry in the table
- [ ] Without an address of the agent, the email has no recipient, and the note says why
- [ ] "Copy" puts the subject and the body on the clipboard, and the page says that it did
- [ ] The reports and the questions build their emails with the same function, and a test covers the link: encoding of spaces, line breaks and "æøå"
- [ ] The page says that Boligradar sends nothing
- [ ] Links and the button work by keyboard
- [ ] Tests use invented homes and addresses
