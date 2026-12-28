# 01: Connect to Datafordeler

**What to build:** The tool can ask Datafordeler questions, and knows the property number and the parcel of each home.

**Blocked by:** none. The real test needs a key, which the user creates

**Status:** done, in two PRs. The first has the client and the key, together with 02. The second has the property

[Datafordeler](https://datafordeler.dk) is where the state gives out its basic registers. We use GraphQL.

Checked on 28 December 2026:

- `https://graphql.datafordeler.dk/<register>/<version>` answers 401 without a key. `BBR/v3`, `MAT/v3`, `DAR/v3` and `VUR/v2` exist.
- A user with a private MitID can create an IT-system with an API key, for data that is not protected. That covers the registers of this ticket and of 03 and 08.
- A new key works after about 15 minutes. According to a web search, it lasts 2 years and can be renewed for 2 more. Confirm this in the portal.

Checked with a key on 28 December 2026:

- The key works for `DAR/v3`, `BBR/v3`, `MAT/v3`, `VUR/v2` and `DAGI/v2`.
- **The key works only in the link**, as `apiKey`. In the headers `X-API-Key`, `apiKey` and `Authorization` it is refused. So no log, error text or test may contain the link.
- For the first minutes, a new key is accepted by some requests and refused by others.
- The service refuses questions about its own fields. But `https://graphql.datafordeler.dk/<register>/<version>/schema` gives them all, with the key.
- A question can hold 100 values and one kind of object. A list comes in pages.
- A key lasts 2 years and can be renewed before it ends. An account with only an e-mail address is enough, as the [official guide](https://datafordeler.dk/media/jajckqtc/guide-til-brugeroprettelse-paa-datafordeler-administration.pdf) says.

How an address leads to a property number (BFE):

```text
house number -> parcel -> property with land -> its number, and all its parcels
dwelling     -> unit in BBR -> condominium -> its number
                            -> building on the land of another -> its number
```

While a surveyor changes the land, a parcel and a property have a preliminary entry beside the valid one. Only the valid one counts.

**The result, on a copy of a real database.** All 107 homes for sale that a search wants were found. Of those with a stated plot, 93 of 97 have the same plot in the register. The register fills 4 plots that no listing states.

The key:

- [x] It has a file of its own in the data folder, `datafordeler-key`, as the key of the address register has
- [x] The README explains how to get it. The page shows when it is missing or refused, with a link. The service does not tell when a key ends, so the page cannot warn before that
- [x] Without the key, everything that works today still works

The client:

- [x] It handles the key, paging, and retries with growing pauses, and gives `Found`, `NotFound` or `Unavailable`
- [x] Answers are stored with their date. An answer is good for 30 days
- [x] Only homes that a search asks for or that the household follows are looked up
- [x] Tests use saved answers about public buildings, such as a town hall. A separate test calls the real service, and runs only when a key is present

The property:

- [x] Each home has its property number and its parcel, when the register has them
- [x] The page shows the registered plot size beside the one of the listing when they differ
