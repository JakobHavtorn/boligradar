# 08: Find out what the registers of schools and daycare give

**What to build:** A written answer: which official figures can we get, and may we?

**Blocked by:** nothing

**Status:** ready-for-agent

Checked in the night to 28 December 2026: all systems of STIL answered "Systemet er pt. lukket". From its published documents we know this:

- [Dagtilbudsregisteret](https://dagtilbudsregister.stil.dk) is free for everyone, and has an export web service.
- The institution register has schools with coordinates.
- The [statistics service](https://api.uddannelsesstatistik.dk) has well-being, grades and staffing. It needs a free key, which a person makes after registering.

- [ ] Do the two registers answer without a key, and may a program ask them? What do they say about each institution?
- [ ] Does the statistics service have figures for one school and one daycare, with their numbers?
- [ ] Can we match an institution to a place in OpenStreetMap by position and name? For how many?
- [ ] The answers stand in this ticket, and ticket 09 gets its criteria from them, or is closed

## Answer so far

Read on 28 December 2026. Several official pages could not be read from here, and some came as stored copies, so points marked "not confirmed" need a look with the key.

| Data | Source | Key | For one school or daycare? |
|---|---|---|---|
| Grades, socioeconomic reference, well-being, absence, class size | [Statistics service](https://api.uddannelsesstatistik.dk/GetStarted) of STIL | Free, after registering | Published for each school. That the service gives them for each school is not confirmed |
| Name, address, position, owner and age group of a daycare | [Dagtilbudsregisteret](https://viden.stil.dk/display/DATIREG/Datamodel) | Not confirmed | Yes. It did not answer today either |
| Staff for each child in daycare | [BOERN8](https://statistikbanken.dk/BOERN8) of Statistics Denmark, 2023 to 2025 | Not confirmed | No, for the municipality only |
| Staff for each child, share of trained staff, opening hours, lunch | [Dagtilbudsportalen](https://uddannelsesstatistik.dk/pages/dagtilbud.aspx) | Not confirmed | Not confirmed. Its older documentation has staff figures for municipalities only |
| School districts | [GeoFA](https://www.opendata.dk/andres-data/skoledistriktsdata) | None mentioned | Yes, all 98 municipalities. See ticket 13 |

- **Schools look good.** An independent site shows the grade average, the socioeconomic reference, well-being and absence [for each school](https://danskeskoler.dk/metode/), and names the statistics of the ministry as its source. Results of the national tests may not be published for a school.
- **Daycare is weak.** Statistics Denmark [advises against](https://www.dst.dk/da/Statistik/dokumentation/statistikdokumentation/boernepasning-foer-skolestart/tilgaengelighed) figures for one daycare from its data, because it checks the data for whole municipalities only. We found no official rating of a daycare.
- **The service:** one address, `POST https://api.uddannelsesstatistik.dk/Api/v1/statistik`, with the key as a bearer token. Its data sets show only after signing in. Small groups are left out.

## What the user does

- [ ] Makes a free profile and key at [the statistics service](https://api.uddannelsesstatistik.dk). The key goes into the data folder, never into this repository
- [ ] Looks in its online tool for the data sets of "Grundskole" and "Dagtilbud", and whether "Institution" is a choice in them

The open points above need the key. Without figures for one daycare, ticket 09 is about schools only.
