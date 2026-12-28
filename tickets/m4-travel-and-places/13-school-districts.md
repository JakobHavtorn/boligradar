# 13: Show the school district of a home

**What to build:** The page of a home names the public school whose district it lies in. A search can use that school as a place.

**Blocked by:** m4-06

**Status:** ready-for-agent

`SPEC.md` said that there is no national source. There is one: [GeoFA](https://www.opendata.dk/andres-data/skoledistriktsdata), where the municipalities keep their school districts. Its page says that all 98 municipalities are in it, and that it is updated each year. It has a map service (WFS) at `https://geofa.geodanmark.dk/ows/fkg/fkg`, the same kind that the shared client of `m3-05` asks. We have read the page and not asked the service.

First, and written here:

- [ ] The name of the layer, its fields, and whether it answers without a key
- [ ] The terms. The page states no licence. When none is found, the page names the source, as for the other registers
- [ ] For 10 public places in different municipalities: does the answer agree with the site of the municipality?

Then:

- [ ] The page shows the school of the district, with the source and the date. It says that the municipality decides, and that districts can change
- [ ] A place in no district, or in several, such as one for the youngest and one for the oldest, shows as that, and never as "no school"
- [ ] A service that does not answer gives "not checked"
- [ ] An automatic place can be "the school of the district", beside "closest" and "best". When we cannot match the school to a place on the map, the trip is unknown
- [ ] Private schools have no district, and the page does not suggest that they do
- [ ] `SPEC.md` names the source under "Other data sources"
