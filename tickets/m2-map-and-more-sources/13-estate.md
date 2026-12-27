# 13: Read Estate's own pages

**What to build:** For a home that Estate sells, the tool reads the page on estate.dk, in the same way as ticket 03 does for Nybolig. The user asked for this on 27 December 2026. Ticket 10 keeps EDC.

**Blocked by:** m2-03, m2-05

**Status:** done

Seen on 27 December 2026 on six listing pages, four houses and two terraced houses, and on one apartment page.

- **Terms:** no terms for use of the website found, by a web search and through the links on its pages. `robots.txt` blocks `/sitecore/` and `/services/recasestatistics/pageview?*`, and allows the listing pages and the sitemaps.
- **Same platform as Nybolig:** Nykredit owns both chains. The sitemaps, the JSON-LD, the text and the table "Økonomien i boligen" have the same structure. So both chains share one parser, `sources/nykredit.py`, and each chain states only what differs.
- **Sitemaps:** `/sitemaps/estate/cases-villa.xml` (1,023 homes) and `cases-terracedhouse.xml` (123).
- **Case number:** the indexes write it as they do for Nybolig, with the ending `est`: `12340000567891234est` is `n8912340000567`. We could test this with one home only. Its number, postcode and address agree with Estate's sitemap and page.
- **Other case numbers:** 56 of the 1,146 homes in the two files have a number in another form, such as `12345` or `1234v567`. We have not seen how an index writes these. Such a home keeps the facts from the index.

What differs from Nybolig's pages:

- **Facts about the home:** they stand in a list of `dt` and `dd`, and not in pairs of `span`.
- **Energy label:** it is a picture. Only its class names the label, such as `-rated-C`. The site's style sheet also has `-rated--` for no label, and the old labels A1 and A2. The reader reports A1 and A2 as a part that it could not read.
- **Coordinates:** the choices of nearby places on the map have them.

What is the same:

- **Rooms:** they come from the JSON-LD. On the home in the user's data, danbolig agrees with the JSON-LD, and "Stue/Værelser" gives one room less.
- **Garage, carport, bathrooms and toilets:** no page has a row for them, so the reader stores none.
- **Sold:** we have not seen how a page says "sold", so the reader leaves it unknown.

For apartments (ticket 09), seen on one page:

- **Sitemap:** `cases-condo.xml` (279 homes), with links such as `/ejerlejlighed/<postcode>/<street>/n<office>/<case>`. There are also `cases-villaapartment.xml` and `cases-housingcooperative.xml`.
- **Address:** `streetAddress` in the JSON-LD has no floor and door. `name` beside it has them, as in "Prøvevej 7, 2. th., 8000 Aarhus C".
- **Labels:** "Etage" gives the floor, as in "2. sal". The page had no row for a lift or an association fee.

- [x] Estate and Nybolig share the parser, and nothing in it asks which chain it reads
- [x] It reads only the sitemap files of the home types that a search uses
- [x] The page is rejected when its case number or its address is not that of the home
- [x] Price, owner cost, living area, plot size, build year, year of rebuilding, energy label, rooms, floors, coordinates, posting date and text are stored
- [x] A 0 or an empty value is unknown
- [x] A garage or carport counts only when a fact on the page states it
- [x] The reader follows "Reading a page" in the spec
- [x] Estate has its own switch in the settings, with the result of the search for terms beside it
- [x] When estate.dk refuses us or does not answer, the other sources still complete
- [x] Tests use invented pages and invented sitemaps with the same structure
- [x] The PR says for what share of the pages each fact is known, without addresses or prices
