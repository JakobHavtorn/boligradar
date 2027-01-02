# 07: The address of the local shop that sells the home

**What to build:** The email of a home goes to the local shop that handles the sale, never to the head office of a chain. Each listing names its shop, and each shop has one address.

**Blocked by:** standalone-02

**Status:** done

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

## Notes: where each of the 14 agents names the shop

One listing page and one shop page of each agent were saved in `~/boligradar-scratch/shops/` on 2 January 2027, by hand, with the pause between requests. "Address" here is the email address of the shop. Every shop page of the 14 also states its postal address; we need only the email one.

| Agent | Where its listing page names the shop | Where the shop's page states its address | Address of the shop |
|---|---|---|---|
| danbolig | The data of the employee card holds `"brokerId": "226"`, `"brokerName": "danbolig Aarhus City"` and the shop's slug. The page also links `/ejendomsmaegler/<town>/` | `danbolig.dk/ejendomsmaegler/<town>/`, allowed by robots.txt (only `/ejendomsmaegler/butik/` is refused): a `RealEstateAgent` in the linked data, with the name and the address | `aarhus-city@danbolig.dk` |
| home | The `RealEstateAgent` in the linked data: `branchCode` 618, name `home Åbyhøj - Aarhus V - Brabrand`, and the link to the shop's page | The same `RealEstateAgent` on the shop's page: `contactPoint.email` and the address | `aabyhoej@home.dk` |
| Nybolig | `vt.tracking.brokerId = '270094'` and `brokerName = 'Nybolig Billund'` in a script; the case number starts with the office number; the page links `/ejendomsmaeglere/<region>/<shop>/` | The linked data of the shop's page: a `RealEstateAgent` with the name, the postal address and the address | `7190@nybolig.dk` |
| Estate | As Nybolig: `brokerId = '270184'`, `brokerName = 'Estate Læsø'`, and the link `/ejendomsmaeglere/<region>/<shop>/` | As Nybolig | `9940@estate.dk` |
| EDC | The page's data holds `agencyNumber` 695 and `agencyName` `EDC Ringkøbing`; its `RealEstateAgent` links the shop's page | The shop's page holds the shop's name, postal address and address in one data block | `695@edc.dk` |
| LokalBolig | The case number starts with the office number; the page's contact button names the shop, `LokalBolig Odense C`, and links `/ejendomsmaegler/<town>/` | The shop's page: a button `shop-contact-email` holds the address, beside the postal address | `odensec@lokalbolig.dk` |
| RealMæglerne | The page holds `ButikId` `R481`, the shop's name `RealMæglerne Holstebro v/Bjerregaard & Engelbredt`, its postal address, and the link `/<shop number>/` | The linked data of the shop's page: a `RealEstateAgent` with the address | `7500@mailreal.dk` |
| &Living | Only `departmentId` 2837 in the case data; the case number starts with it. No name, no link to a page of the shop | Each shop has a page under `/kontakt/<town>/`, but the listing does not link it, and the site has no map from the number to it. It states no general address of the shop: only the personal ones of its employees | none |
| Bjørn & Byskov | Only `departmentId` 2484 in the case data | One page `/filialer/` describes all shops in prose, with no map from the number, and no address per shop | none |
| Nonbo & Eland | Only `departmentId` 2297 in the case data | One page `/kontakt/` names both shops with their postal addresses, but no map from the number and no address per shop | none |
| Lokalt Liebhaveri | The agent has one office. Its pages name no shop: the agent is its own shop | `lokaltliebhaveri.dk/kontakt/`: `Lokalt Liebhaveri`, Dalgas Avenue 40, 8000 Aarhus C | the general one, `info@lokaltliebhaveri.dk` |
| Lilienhoff | Only `departmentId` 3003 in the case data | Each shop has a page under `/kontakt/lilienhoff-<town>/`, but the listing does not link it, and the site has no map from the number to it. The pages state only the chain's address | none |
| Byens Bolig | The agent has one office. Its pages name no shop: the agent is its own shop | `byens-bolig.dk/kontakt`: Byens Bolig, Sankt Peders Vej 4, 2900 Hellerup | the general one, `info@byens-bolig.dk` |
| Gravelstone | The agent has one office. Its pages name no shop: the agent is its own shop | `gravelstone.dk/kontakt-os/`: Gravelstone, Frederiks Allé 151, 8000 Aarhus C | the general one, `mail@gravelstone.dk` |

Decisions that follow from the notes:

- The readers read the shop from the listing page: its number, its name when the page states one, and the link to its page when the page states one. danbolig, home, Nybolig, Estate, EDC, LokalBolig and RealMæglerne name all three; the four Mindworking chains name the number only; Byens Bolig, Gravelstone and Lokalt Liebhaveri name no shop, because the agent is its own shop.
- The collector reads the page of a shop when the listing names a link, once and again after 90 days. A read that fails counts as a read, so a shop whose page is down waits 90 days for the next try: it never hammers a site.
- The pages of home and EDC state the address of the shop on the listing itself, but no listing-level address comes back: the shop's own page is the one source of it, and reading it keeps one path for every chain.
- The four Mindworking chains that name a shop give it no address: their listings get no recipient, and the note says why. Their general address is the head office of the chain, and the email goes there never.
- A listing whose reader names no shop falls back to the general address of its agent. Only single-office agents name no shop, so this never sends a chain's email to its head office.

## Acceptance criteria

- [x] The ticket notes, for each of the 14 agents, where its pages name the shop and its address
- [x] Each reader that can name the shop of a listing does so, and a new migration adds the shops and the link from a listing to its shop
- [x] The collector reads the page of a new shop once, and again after 90 days, by the rules for collecting
- [x] Both emails, for the reports and for the questions, go to the address of the shop that handles the sale, never to the head office of a chain
- [x] The note names the shop that the email goes to
- [x] Without a shop and without a general address, the email has no recipient, and the note says why
- [x] Tests use invented homes, shops and addresses
