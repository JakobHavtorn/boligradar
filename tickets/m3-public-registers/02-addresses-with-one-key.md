# 02: Look up addresses with the same key

**What to build:** The tool finds addresses through Datafordeler, so that the household needs one key that lasts, and not a second one that ends after 14 days.

**Blocked by:** m3-01

**Status:** done

Today we use Bifrost on Dataforsyningen. Its key lasts at most 14 days on a personal account. A key of an organisation lasts up to 2 years, but [Klimadatastyrelsen](https://docs.dataforsyningen.dk/brugerstyring/organisation) approves only organisations. Datafordeler has the address register itself (DAR).

Bifrost also gives the borders of postcodes and municipalities on the map, and the postcodes that a drawing touches. They need a new source too, before its key can go.

Bifrost searches in free text. DAR probably does not. But we compare every part of the address ourselves and ignore the score of Bifrost, so an exact question can be enough.

Checked on 28 December 2026, with two town halls: `DAR_Husnummer` finds an exact address such as "Rådhuspladsen 1, 1550 København V", also several in one question, in 0.1 seconds. The ID of the one in Copenhagen is the same as in Bifrost. `DAGI/v2` answers too, and is the likely source of the borders.

**Decide first.** On a copy of a real database, look up all homes in DAR, and compare the answers with those of Bifrost. Replace Bifrost only when DAR finds at least the same homes, with the same address IDs. Otherwise close the ticket and write down why.

**The result, on a copy of a real database, 28 December 2026.** DAR found all 180 homes that Bifrost had found. Each has the same ID, position and municipality. One question at a time, all of them took 4 seconds. So DAR replaces Bifrost.

DAR has no free text search. We get all roads of a postcode, and compare the names with our own rules. The borders of DAGI are very detailed, so we simplify them to 15 metres.

- [x] The comparison is in this ticket, as counts
- [x] If DAR replaces Bifrost, the old client, its key file, its notice on the page and its text in the README are gone
- [x] The borders and the drawings work without Bifrost, or the ticket says why its key stays
- [x] Homes keep their address IDs, so that the drawings and the combined homes do not change
