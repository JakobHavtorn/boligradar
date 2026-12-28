# 01: Connect to Datafordeler

**What to build:** The tool can ask Datafordeler questions, and knows the property number and the parcel of each home.

**Blocked by:** none. The real test needs a key, which the user creates

**Status:** ready-for-agent

[Datafordeler](https://datafordeler.dk) is where the state gives out its basic registers. We use GraphQL.

Checked on 28 December 2026:

- `https://graphql.datafordeler.dk/<register>/<version>` answers 401 without a key. `BBR/v3`, `MAT/v3`, `DAR/v3` and `VUR/v2` exist.
- A user with a private MitID can create an IT-system with an API key, for data that is not protected. That covers the registers of this ticket and of 03 and 08.
- A new key works after about 15 minutes. According to a web search, it lasts 2 years and can be renewed for 2 more. Confirm this in the portal.

Checked with a key on 28 December 2026:

- The key works for `DAR/v3`, `BBR/v3`, `MAT/v3`, `VUR/v2` and `DAGI/v2`.
- **The key works only in the link**, as `apiKey`. In the headers `X-API-Key`, `apiKey` and `Authorization` it is refused. So no log, error text or test may contain the link.
- For the first minutes, a new key is accepted by some requests and refused by others.
- The service does not list its own fields. The documentation must tell them.

To find out first:

- How does an address ID lead to a property number (BFE)? For an apartment, the building belongs to the parent property.
- Which questions can hold many homes at once, and what are the limits?

The key:

- [ ] It has a file of its own in the data folder, `datafordeler-key`, as the key of the address register has
- [ ] The README explains how to get it. The page shows when it is missing, refused or close to its end, with a link
- [ ] Without the key, everything that works today still works

The client:

- [ ] It handles the key, paging, and retries with growing pauses, and gives `Found`, `NotFound` or `Unavailable`
- [ ] Answers are stored with their date. An answer is good for 30 days
- [ ] Only homes that a search asks for or that the household follows are looked up
- [ ] Tests use saved answers about public buildings, such as a town hall. A separate test calls the real service, and runs only when a key is present

The property:

- [ ] Each home has its property number and its parcel, when the register has them
- [ ] The page shows the registered plot size beside the one of the listing when they differ
