# 02: Read the text of a listing

**What to build:** The button "Read this home" sends the listing text and the known fields to the model, and stores the facts with their quotes.

**Blocked by:** m5-01

**Status:** ready-for-agent

- [ ] The schema covers the catalogue of the specification for milestone 5: condition; age of roof, windows, kitchen and bathroom; bedrooms; home office; open kitchen; utility room; everything on one floor; guest room; garden direction; privacy; view; unused attic; garages and carports; questions for the agent
- [ ] Each home type has its own group, such as lift and balcony direction for apartments
- [ ] The rules under "Checking and retrying" of the specification hold, with at most two retries. Accepted facts do not go back to the model
- [ ] A number or a year must be in its quote, as a digit or a Danish word
- [ ] Every attempt is stored, so that we can count the rejections for each field
- [ ] The facts belong to a listing, and to the exact text that was read. A changed text marks them as old, and they can be read again
- [ ] A home with several listings reads each text, and a fact names its listing
- [ ] The user can let the tool read by itself. It then reads homes that fit the hard limits of a search, the best scores first, up to the daily limit
- [ ] A listing without a text says so, and nothing is sent
- [ ] A test holds orders to the model in a listing, and they change nothing
