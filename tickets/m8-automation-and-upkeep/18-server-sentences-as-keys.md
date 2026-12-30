# 18: The server sends keys, not sentences

**What to build:** Each sentence of the server that the page shows goes out as a key with its values. The page writes it in the chosen language.

**Blocked by:** m8-09

**Status:** ready-for-agent

ADR 0001 decides this. The sentences stand in many Python files: names and help texts of fields, reasons why a value is unknown, warnings and red flags, lines of an estimate, notes of the registers, and errors.

- [ ] Each of these goes out as a key and its values, in a type that `model` holds, and the page has the text in both languages
- [ ] A test fails when the server sends a key that the page lacks
- [ ] An error that the page does not know still shows, in English
- [ ] The commands in the terminal stay in English
