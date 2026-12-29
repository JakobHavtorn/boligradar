# 03: Read the text of a listing

**What to build:** The button "Read this home" sends the listing text and the known fields of one home to the model, and stores the facts with their quotes.

**Blocked by:** m5-01

**Status:** done

- [x] The schema covers the catalogue of the specification for milestone 5: condition; age of roof, windows, kitchen and bathroom; bedrooms; home office; open kitchen; utility room; everything on one floor; guest room; garden direction; privacy; view; unused attic; garages and carports; questions for the agent
- [x] Each home type has its own group, such as lift and balcony direction for apartments
- [x] The rules under "Checking and retrying" of the specification hold, with at most two retries. Accepted facts do not go back to the model
- [x] A number or a year must be in its quote, as a digit or a Danish word. The quote must also name the thing, such as "soveværelse" for bedrooms, because "4 værelser" is not 4 bedrooms
- [x] Every attempt is stored, so that we can count the rejections for each field
- [x] The facts belong to a listing, and to the exact text that was read. A changed text marks them as old, and they can be read again
- [x] A home with several listings reads each text, and a fact names its listing
- [x] The text that was read stays, also when the agent changes the listing. The page shows what the agent removed or added
- [x] A listing without a text says so, and nothing is sent
- [x] A test proves that the call has no tools, that the listing is marked as data, and that a fact without a valid quote is rejected
- [x] The time and the cost are measured with an invented listing of normal length and the full schema

Measured on 28 December 2026 with `claude-haiku-5-5`, an invented listing of 251 words and the full schema: 27 seconds and $0.0046, with two retries. The first call alone took 13 seconds and $0.0027. The two retries were for one fact, whose rule was too narrow. We widened the rule.
