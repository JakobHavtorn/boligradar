# 02: Look up addresses with the same key

**What to build:** The tool finds addresses through Datafordeler, so that the household needs one key that lasts, and not a second one that ends after 14 days.

**Blocked by:** m3-01

**Status:** ready-for-agent

Today we use Bifrost on Dataforsyningen. Its key lasts at most 14 days on a personal account. A key of an organisation lasts up to 2 years, but [Klimadatastyrelsen](https://docs.dataforsyningen.dk/brugerstyring/organisation) approves only organisations. Datafordeler has the address register itself (DAR).

Bifrost searches in free text. DAR probably does not. But we compare every part of the address ourselves and ignore the score of Bifrost, so an exact question can be enough.

**Decide first.** On a copy of a real database, look up all homes in DAR, and compare the answers with those of Bifrost. Replace Bifrost only when DAR finds at least the same homes, with the same address IDs. Otherwise close the ticket and write down why.

- [ ] The comparison is in this ticket, as counts
- [ ] If DAR replaces Bifrost, the old client, its key file, its notice on the page and its text in the README are gone
- [ ] Homes keep their address IDs, so that the drawings and the combined homes do not change
