# 12: Read LokalBolig's own pages

**What to build:** For a home that LokalBolig sells, the tool reads the page on lokalbolig.dk, in the same way as ticket 03 does for Nybolig. The user asked for this on 27 December 2026, because LokalBolig probably sells the largest group of homes whose agent we could not name.

**Blocked by:** m2-03, m2-05

**Status:** done

In the data of that day, LokalBolig turned out to be the second largest group: 11 homes, after 13 with a number of 8 digits.

Seen on 27 December 2026 on 11 pages of houses and terraced houses, and on one apartment page.

- **Terms:** no terms for use of the website found, by a web search and through the links on its pages. `robots.txt` allows everything except `/cookiepolitik` and `/datapolitik`. We did not open these two.
- **Sitemap:** `/bolig/sitemap.xml` has all 2,118 homes in one file, with links such as `/bolig/<type>/<town>/<postcode>/<street>/<case>`.
- **Case number:** the indexes write LokalBolig's own number, then its office in five digits, then `lok`: `12-X000345618012lok` is `12-X0003456`. The page states the office as `shopNumber`. All 11 homes with this form are in the sitemap, with the same number and the same address.
- **The ending `lok` is not enough:** the indexes also have numbers such as `LL00001231234lok`. None of these 6 homes is in the sitemap, by number or by address. So they are not LokalBolig's, and their agent stays unknown. We do not know which agent it is.
- **Other forms:** 5 links in the sitemap have another form, such as `12-000345` or a small `x`. We have not seen how an index writes these. Such a home gets no page from us.
- **Page:** Next.js puts all facts about the case in the page as JSON. No other host is needed.

What the pages showed:

- **Plot:** for a terraced house in an association, the JSON had the plot of the whole association. The page's own table left the row "Grundareal" out. So the reader takes the plot only when the table has that row.
- **Garage and carport:** they stand in a list of other buildings, each with a name and an area, such as "Garage" or "Integreret garage".
- **Floors:** "Etager" can include the basement.
- **Sold:** the scripts of the site use the mark `SOLD`. We have not seen a page with it. The reader takes an unknown mark as "not stated".
- **Year of rebuilding:** no page states it.

For apartments (ticket 09), seen on one page:

- **Sitemap:** the same file. The type in the link is `ejerlejlighed` (385 homes), `lejlighed` (222), `villalejlighed` or `andelsbolig`, among others. We did not check what `lejlighed` holds. The reader does not look at the type, so it finds apartments already.
- **Address:** `floor` and `doorLocation` in the JSON, such as "st" and "th". The reader checks them already. The link can leave the door out. `door` can hold the house number, so do not use it.
- **Floors:** "Etager" and `floorCount` give the floors of the building, and not of the apartment.
- **Plot:** the JSON had the plot of the association, and the table did not.
- **Labels:** the table had "Altan", and another page had "Husdyr tilladt". The apartment page had no row for a lift, a floor or an association fee.

- [x] The case numbers of the indexes are compared with LokalBolig's sitemap, and only the proven form names LokalBolig
- [x] It reads one sitemap file, once in each run
- [x] The page is rejected when its case number or its address is not that of the home
- [x] Price, owner cost, living area, plot size, rooms, bathrooms, toilets, floors, build year, energy label, garage, carport, coordinates, posting date and text are stored
- [x] The plot of an association is never the plot of the home
- [x] A 0 or an empty value is unknown
- [x] A garage or carport counts only when the page lists it as a building. Its name in a photo or in the text is not enough
- [x] The reader follows "Reading a page" in the spec
- [x] LokalBolig has its own switch in the settings, with the result of the search for terms beside it
- [x] When lokalbolig.dk refuses us or does not answer, the other sources still complete
- [x] Tests use invented pages and an invented sitemap with the same structure
- [x] The PR says for what share of LokalBolig's listings each fact is known, without addresses or prices
