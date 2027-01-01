# 02: Draft an email to the agent with the open questions

**What to build:** Each listing knows the local shop that sells the home, and the address of that shop. Below "Questions for the agent" on the page of a home, a link "Write to the agent" opens an email in the user's own mail program. The email lists the questions that are not answered yet. Boligradar sends nothing.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The household collects questions for the agent: its own, those that the model suggests after a reading, and those of "Prepare a viewing" (m5-14). Today the user copies them into an email by hand, one at a time. The page can draft that email in one press.

## What we have

- `NoteSection.tsx` lists the questions (`Notes.questions`: `text`, `is_answered`). Questions of the model are in Danish. Questions that the user types can be in any language.
- `DocumentSection.tsx` `AskForReports` already drafts a Danish email to the agent with a `mailto:` link: the address and case number of the listing, a greeting, and "Venlig hilsen". The page says: "Boligradar sends nothing."
- `house.listing.case_number` comes from the listings. `house.listing.agent` names the selling agent, such as "Nybolig" or "danbolig".
- `house.listing.email` is the first email link on the agent's own listing page (`stated_email`, migration 0036). We have it for only 213 of 777 listings that we read. The pages of danbolig, LokalBolig and RealMæglerne have none.

## The address of the shop that sells the home

The email goes to the local shop that handles the sale, never to the head office of a chain. In Boligradar, the agent is the chain, such as Nybolig or danbolig, and a chain has many shops. So each listing also names its **shop**, and each shop has one address.

- **The listing's own address first.** When the listing page states an address (`stated_email`), it is usually that of the shop or of the person who handles the sale. Keep it, as today.
- **Else the address of the shop.** The listing page names the shop. danbolig, for example, has `"brokerId": "098"` and `"brokerName": "danbolig Viby J - Højbjerg - Tranbjerg - Hasselager"` in its data, and the case number starts with the same number. The shop's own page on the chain's site states its address.
- **Else no address.** The email opens with no recipient. Never the address of a head office.

How:
- A **shop** has the agent, its number or link on the chain's site, its name, its address, and the date that we read it. It lives in a table of its own. A listing refers to its shop.
- The readers read the shop from the listing page. Each reader that can name the shop does so. A source without a shop on its pages keeps only the listing's own address.
- The collector reads the page of a shop once, when a listing first names it, and again after 90 days. It follows the rules for collecting: robots.txt, one request at a time, and the pause. Tests use invented pages.
- `ListingView.email` becomes the address of the listing, else of its shop. `ListingView` also gets the name of the shop, so that the note can say who the email goes to.
- A chain with a single office, such as Byens Bolig or Gravelstone, is its own shop.

First step: save one listing page and one shop page of each of the 14 agents in the scratchpad, never in the repository. Note in this ticket where each names the shop and its address. A source that names no shop says so here.

## Design

- One function builds the `mailto:` link for both drafts, so that the reports and the questions write the same way. Move it out of `DocumentSection.tsx` to a module of its own, with a test.
- Subject: `Spørgsmål til <street>, <postcode> <city>`, with ` (sag <case number>)` when known.
- Body, in Danish: "Hej", a line that names the home, the open questions as a numbered list in the order of the page, and "Venlig hilsen". The user writes the name in the mail program. Answered questions stay out.
- Without an address, the link is still there with an empty "To". The note says so, and links to the listing, as "Get the reports" does.
- Without open questions, the link is not there.
- A `mailto:` link can be too long for some mail programs. Beside the link, a "Copy" button puts the subject and body on the clipboard.
- The privacy switch of m5-10 does not matter here: the user sees the email and sends it.

## Acceptance criteria

- [ ] "Write to the agent" below the questions opens a Danish email to the agent of the listing, with the open questions as a numbered list
- [ ] Answered questions are not in the email. Without open questions there is no link
- [ ] The ticket notes, for each of the 14 agents, where its pages name the shop and its address
- [ ] Each reader that can name the shop of a listing does so, and a new migration adds the shops and the link from a listing to its shop
- [ ] The collector reads the page of a new shop once, and again after 90 days, by the rules for collecting
- [ ] Both emails, for the reports and for the questions, go to the listing's own address, else to its shop's. Never to a head office
- [ ] The note names the shop that the email goes to
- [ ] Without an address, the email has no recipient, and the note says why
- [ ] "Copy" puts the subject and the body on the clipboard, and the page says that it did
- [ ] The reports and the questions build their emails with the same function, and a test covers the link: encoding of spaces, line breaks and "æøå"
- [ ] The page says that Boligradar sends nothing
- [ ] Links and the button work by keyboard
- [ ] Tests use invented homes and addresses
