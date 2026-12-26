# 04: Find the address ID and coordinates of each home

**What to build:** The tool looks up each home in the official address register, and stores its address ID, its coordinates and its municipality.

**Blocked by:** m2-01

**Status:** ready-for-agent

This is the first integration under "Public data" in the spec, so it also builds the shared interface with `Found`, `NotFound` and `Unavailable`.

Read on 26 December 2026 in the [documentation of Bifrost](https://docs.dataforsyningen.dk/bifrost), but not tried, because it needs a key:

- Bifrost is the state's API for finding addresses. The old one, DAWA, answers 401.
- `POST https://bifrost.dataforsyningen.dk/resolve` takes a text or address parts, or a list of up to 1,000 of them. There is no rate limit. A busy server answers 503 with `Retry-After`.
- A match has a type, `entrance` (a house number) or `unit` (with floor or door), the register's own ID under `meta.upstream`, a point, the municipality, and a confidence such as `A`, `B` or `C`.
- Coordinates are EPSG:25832. There is no WGS84 output.
- The data is free under CC BY 4.0, with credit: "Adressedata: Klimadatastyrelsen, CC BY 4.0".
- The key is free. On a personal account it lasts at most 14 days and can be renewed, and the key stays the same. In an organisation it can last 2 years.

The key:

- [ ] The settings hold the key, in the local data folder only. It is sent in the `Authorization` header, never in a link, and never logged
- [ ] The settings file explains how to get a key, and that a key from an organisation lasts longer
- [ ] Without a key, or when it has expired, everything else works. The page says what is missing and how to fix it

The lookup:

- [ ] New homes, and homes whose address changed, are looked up together in one request after each collection. The homes that are already stored are looked up the first time
- [ ] The register's own ID is stored, not only Bifrost's, together with the point and the date of the answer
- [ ] A match counts only when street, number, letter, floor, door and postcode agree with the listing. Anything else is "address not found", and never a neighbour
- [ ] When the service does not answer, the home is looked up again in the next run. The page never shows this as "not found"
- [ ] Coordinates are converted to WGS84, and a test checks them against known points
- [ ] The point from the register is preferred. Without one, the point from a listing is used
- [ ] Tests use saved answers for invented or public addresses, such as a town hall. A separate test calls the real service, and runs only when a key is present

On the page:

- [ ] The house page shows the address as found, not found or not looked up, with source and date
- [ ] The credit stands wherever the data is shown

Not in this ticket: matching listings on address IDs (05), and property numbers.
