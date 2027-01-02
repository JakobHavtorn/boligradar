# 07: The address of the local shop that sells the home

**What to build:** The email of a home goes to the local shop that handles the sale, never to the head office of a chain. Each listing names its shop, and each shop has one address.

**Blocked by:** standalone-02

**Status:** ready-for-agent

## Why

Standalone-02 built the email to the agent, with one general address of each business. A chain such as Nybolig or danbolig has many shops, and its general address is a central one: the chain must pass the email on to the shop. The shop that handles the sale can answer at once.

## What we have

- `sources/contacts.py` (standalone-02) holds one address per agent, with the page and the date of the check. `ListingView.email` reads it by the agent's name.
- `web/src/mail.ts` builds both drafts, with the Copy button and the tests.
- `house.listing.case_number` comes from the listings. `house.listing.agent` names the chain.
- standalone-02 removed the stated address of the listing and dropped `listings.email`.

## The address of the shop

- **The shop of the listing first.** The listing page names the shop. danbolig, for example, has `"brokerId": "098"` and `"brokerName": "danbolig Viby J - Højbjerg - Tranbjerg - Hasselager"` in its data, and the case number starts with the same number. The shop's own page on the chain's site states its address.
- **Else the general address of the agent,** for a chain with a single office, such as Byens Bolig or Gravelstone: the agent is its own shop.
- **Else no address.** The email opens with no recipient.

How:

- A **shop** has the agent, its number or link on the chain's site, its name, its address, and the date that we read it. It lives in a table of its own. A listing refers to its shop.
- The readers read the shop from the listing page. Each reader that can name the shop does so. A source without a shop on its pages says so.
- The collector reads the page of a shop once, when a listing first names it, and again after 90 days. It follows the rules for collecting: robots.txt, one request at a time, and the pause. Tests use invented pages.
- `ListingView.email` becomes the address of the shop, else the general address of a single-office agent. `ListingView` also gets the name of the shop, so that the note can say who the email goes to.
- A listing-level address may come back with this work, if the pages of some agents state the address of the shop on the listing itself. The ticket decides this when it notes where each agent names the shop.

First step: save one listing page and one shop page of each of the 14 agents in the scratchpad, never in the repository. Note in this ticket where each names the shop and its address. A source that names no shop says so here.

## Acceptance criteria

- [ ] The ticket notes, for each of the 14 agents, where its pages name the shop and its address
- [ ] Each reader that can name the shop of a listing does so, and a new migration adds the shops and the link from a listing to its shop
- [ ] The collector reads the page of a new shop once, and again after 90 days, by the rules for collecting
- [ ] Both emails, for the reports and for the questions, go to the address of the shop that handles the sale, never to the head office of a chain
- [ ] The note names the shop that the email goes to
- [ ] Without a shop and without a general address, the email has no recipient, and the note says why
- [ ] Tests use invented homes, shops and addresses
