# 13: Show the school district of a home

**What to build:** The page of a home names the public school whose district it lies in. A search can use that school as a place.

**Blocked by:** m4-06

**Status:** done, apart from the comparison with the sites of the municipalities. A person must do that

`SPEC.md` said that there is no national source. There is one: [GeoFA](https://www.opendata.dk/andres-data/skoledistriktsdata), where the municipalities keep their school districts. Its page says that all 98 municipalities are in it, and that it is updated each year. It has a map service (WFS) at `https://geofa.geodanmark.dk/ows/fkg/fkg`, the same kind that the shared client of `m3-05` asks. The list of layers answered without a key on 28 December 2026. The layer is `fkg:t_5710_born_skole_dis`, "Børne- og skoledistrikter", in EPSG:25832. One question for a single district failed with an error of the server, so we have not seen the fields yet.

The [terms](https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/) are CC BY 4.0 for "Geografiske fagdata i GeoDanmark", which is the full name of GeoFA. They ask for the credit "@geodanmark" with a link to the terms.

First, and written here:

- [x] The fields of the layer, and whether a question about one point works. Which of them tells the school, and the grades that the district is for?
- [ ] For 10 public places in different municipalities: does the answer agree with the site of the municipality?

Found on 30 December 2026:

- The layer has its schema in the name: `fkg:fkg.t_5710_born_skole_dis`. The short name gives the error of the server that we saw on 28 December.
- The service does not read `cql_filter`. It answers with the first objects of the layer, all in Kolding. A `bbox` works. It compares boxes only, so the client checks that the shape holds the point.
- `udd_distrikt_navn` names the district, which is mostly the name of the school. `udd_distrikt_type` is "Skole", "Børne" (daycare) or "SSP" (crime prevention). `starttrin`, `starttrin_kode` and `slutttrin` (with three t) give the grades. `statuskode` 3 is "Gældende / Vedtaget". The shapes are in EPSG:25832.
- One place can lie in several districts: one for grades 0 to 6 and one for 7 to 9, and one for 10th grade. A municipality can store one district in several parts.

The answers for 10 public places. They agree with the school that is known to lie near each place, but nobody has compared them with the sites of the municipalities:

| Place | Districts of the type "Skole" |
|---|---|
| Aarhus Rådhus | Frederiksbjerg Skole, 0. to 9. klasse |
| Københavns Rådhus | Den Classenske Legatskole, 0. to 9. klasse |
| Odense Rådhus | Vestre Skole, 0. to 6.; Vestre Skole_Udskoling, 7. to 9. |
| Aalborg Rådhus | Sønderbroskolen, 0. to 9. |
| Kolding Rådhus | Aalykkeskolen, 0. to 9.; Brændkjærskolen, 10. |
| Vejle Rådhus | Vejle Midtby Skole, 0. to 6. and 7. to 9.; Unge Center Vejle, 10. |
| Roskilde Domkirke | Absalons Skole, Førskole to 10. klasse |
| Esbjerg Rådhus | Danmarksgades Skole, 0. to 9. |
| Viborg Domkirke | Vestre Skole, 0. to 9. |
| Kronborg | Helsingør, 0. to 9.; Helsingør 10.klasse, 10. |

Then:

- [x] The page shows the school of the district, with the credit and the date. It says that the municipality decides, and that districts can change
- [x] A place in no district, or in several, such as one for the youngest and one for the oldest, shows as that, and never as "no school"
- [x] A service that does not answer gives "not checked"
- [x] An automatic place can be "the school of the district", beside "closest" and "best". When we cannot match the school to a place on the map, the trip is unknown
- [x] Private schools have no district, and the page does not suggest that they do
- [x] `SPEC.md` names the source under "Other data sources"
