# 03: Read Nybolig's own pages

**What to build:** For a home that Nybolig sells, the tool reads the page on nybolig.dk, in the same way as ticket 02 does for home.

**Blocked by:** m2-02

**Status:** ready-for-agent

Seen on 26 December 2026 on two listing pages, one house and one terraced house. Verify before use.

- **Terms:** no terms for use of the website found, by a web search and through the links on its pages. `robots.txt` blocks `/soegeresultat-boliger?*` and allows the listing pages and the sitemaps.
- **Sitemaps:** `https://www.nybolig.dk/sitemap.xml` names one file per home type, such as `cases-villa.xml` (4,535 homes) and `cases-terracedhouse.xml` (419).
- **Link:** `/villa/<postcode>/<street>/n<office>/<case>`. It has no house number, so check the address on the page.
- **Case number:** danbolig's `propertyId` is `<4 digits><7-digit number><6-digit office>nyb`, and Nybolig's case is `n<office><number>`: `12340000567891234nyb` is `n8912340000567`. In a test, 22 of 24 homes were in the two files this way. We do not know why two were missing.
- **Page:** the facts are in HTML, as a label followed by a value. The page has "Kontantpris", "Ejerudgift pr. md.", "Boligareal", "Bygget/Ombygget", "Grundstørrelse", "Energimærke" and "Stue/Værelser". JSON-LD has the address, the posting date and the text.
- **A 0 can mean unknown:** one page said "0/0" for "Stue/Værelser", while its data said 8 rooms.

- [ ] The adapter uses the interface from ticket 02. If that needs a special case for Nybolig, change the interface
- [ ] It reads only the sitemap files of the home types that a search uses
- [ ] The page is rejected when its case number or its address is not that of the home
- [ ] Price, owner cost, living area, plot size, build year, energy label, rooms, posting date and text are stored
- [ ] "Bygget/Ombygget" gives the build year, and never the year of rebuilding
- [ ] A 0 for rooms is unknown
- [ ] A garage or carport counts only when a fact on the page states it. Its name in a photo list or in the text is not enough
- [ ] The reader follows "Reading a page" in the spec
- [ ] Nybolig has its own switch in the settings, with the result of the search for terms beside it
- [ ] When nybolig.dk refuses us or does not answer, the other sources still complete
- [ ] Tests use invented pages and invented sitemaps with the same structure
- [ ] After a real collection, the PR says for what share of Nybolig's listings the owner cost is known, without addresses or prices
