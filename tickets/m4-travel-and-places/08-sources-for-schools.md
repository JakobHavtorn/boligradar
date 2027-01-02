# 08: Find out what the registers of schools and daycare give

**What to build:** A written answer: which official figures can we get, and may we?

**Blocked by:** nothing

**Status:** waits for the user, from 4 January 2027. The systems of the ministry are closed until then. The user confirmed on 2 January 2027 that they will do the steps then

Checked twice in the night to 28 December 2026, last at 05:50: all systems of STIL answered "Systemet er pt. lukket". On 30 December 2026 the user found the reason at the statistics service: "Undervisningsministeriets systemer er lukket fra den 23. december 2026 kl. 15:00 til den 4. januar 2027 kl. 8:00." Look again in the first week of 2027: the user makes the key, and an agent asks the two registers. From its published documents we know this:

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
- **Daycare has no figure for the whole country.** The government dropped the duty to report staff for each daycare in March 2024. In April 2025, 3 of the 20 largest municipalities said that they would publish it: Copenhagen, Randers and Gladsaxe ([Børn&Unge](https://bupl.dk/boern-unge/nyheder/langt-de-fleste-kommuner-vil-hemmeligholde-normeringer)). Statistics Denmark [advises against](https://www.dst.dk/da/Statistik/dokumentation/statistikdokumentation/boernepasning-foer-skolestart/tilgaengelighed) figures for one daycare from its data.
- **Each daycare has an inspection report.** The municipality must publish one [at least every two years](https://baebm.dk/arbejdsomraader/dagtilbud/tilsyn-med-dagtilbud), also for private daycares, on the site of the daycare. We found no collection for the whole country. [Copenhagen](https://kk.dk/borger/pasning-og-skole/kvalitet-og-tilsyn/paedagogisk-tilsyn-i-dagtilbud) inspects each year and judges six areas in words, without a grade. So the page can help the user find the report, and cannot compare daycares by it.
- **The service:** one address, `POST https://api.uddannelsesstatistik.dk/Api/v1/statistik`, with the key as a bearer token. Its data sets show only after signing in. Small groups are left out. We found no end date for a key. The profile, and the key with it, [goes away after 12 months without use](https://api.uddannelsesstatistik.dk/Privacy). Its [terms](https://api.uddannelsesstatistik.dk/Terms) could not be read from here.

## What the user does

- [ ] Makes a free profile and key at [the statistics service](https://api.uddannelsesstatistik.dk). The key goes into the data folder, never into this repository. Ticket `m8-02` makes a page for it
- [ ] Looks in its online tool for the data sets of "Grundskole" and "Dagtilbud", and whether "Institution" is a choice in them
- [ ] Reads the terms of the service: may a private program store the figures?

The open points above need the key. Ticket 09 can be about schools first. For a daycare, it can link to the site of the daycare for the inspection report.
