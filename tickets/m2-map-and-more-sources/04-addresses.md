# 04: Find the address ID and coordinates of each home

**What to build:** The tool looks up each home in the official address register, and stores its address ID, its coordinates and its municipality.

**Blocked by:** m2-01

**Status:** done

This is the first integration under "Public data" in the spec, so it also builds the shared interface with `Found`, `NotFound` and `Unavailable`.

Read on 26 December 2026 in the [documentation of Bifrost](https://docs.dataforsyningen.dk/bifrost), and then tried with a key:

- Bifrost is the state's API for finding addresses. The old one, DAWA, answers 401.
- `POST https://bifrost.dataforsyningen.dk/resolve` takes a text or address parts, or a list of up to 1,000 of them. There is no rate limit. A busy server answers 503 with `Retry-After`.
- A match has a type, `entrance` (a house number) or `unit` (with floor or door), the register's own ID under `meta.upstream`, a point, the municipality, and a confidence such as `A`, `B` or `C`.
- Coordinates are EPSG:25832. There is no WGS84 output.
- The data is free under CC BY 4.0, with credit: "Adressedata: Klimadatastyrelsen, CC BY 4.0".
- The key is free. On a personal account it lasts at most 14 days and can be renewed, and the key stays the same. In an organisation it can last 2 years.

The key:

- [x] The key has a file of its own in the local data folder, `dataforsyningen-key`. It is sent in the `Authorization` header, never in a link, and never logged
- [x] The README explains how to get a key, and that a key from an organisation lasts longer
- [x] Without a key, or when it has expired, everything else works. The page says what is missing and how to fix it

The lookup:

- [x] New homes, and homes whose address changed, are looked up together in one request after each collection. The homes that are already stored are looked up the first time
- [x] The register's own ID is stored, not only Bifrost's, together with the point and the date of the answer
- [x] A match counts only when street, number, letter, floor, door and postcode agree with the listing. Anything else is "address not found", and never a neighbour
- [x] When the service does not answer, the home is looked up again in the next run. The page never shows this as "not found"
- [x] Coordinates are converted to WGS84, and a test checks them against known points
- [x] The point from the register is preferred. Without one, the point from a listing is used
- [x] Tests use saved answers for invented or public addresses, such as a town hall. A separate test calls the real service, and runs only when a key is present

On the page:

- [x] The house page shows the address as found, not found or not looked up, with source and date
- [x] The credit stands wherever the data is shown

Changed while building:

- The key first had its place in the settings. Now it has its own file, so that the settings hold no secret and can be shown to others.
- The README explains the key, because an existing settings file never gets new comments.
- For a house number that does not exist, the service answers with a neighbour, with a score of up to 0.97. So the tool compares every part of the address and ignores the score.
- An address that was not found is looked up again after 30 days, because the register can get it later.

Result on 26 December 2026, on a copy of a real database: 99 of 99 homes found, in one request. For the 9 homes where danbolig states a position, it is the same as the register's.

Not in this ticket: matching listings on address IDs (05), and property numbers.
