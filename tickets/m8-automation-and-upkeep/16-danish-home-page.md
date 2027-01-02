# 16: The home page in English and Danish

**What to build:** Every text of the home page comes from `web/src/texts`, in both languages: the head, all sections, the chat about a home, the viewing and its printed page.

**Blocked by:** m8-09

**Status:** done

ADR 0001 says how: a key in `texts/en.ts`, the same key in `texts/da.ts`, and a function for a text with values. Use the terms of `GLOSSARY.md`. Add each converted file to the list of the lint rule in `web/eslint.config.js`.

- [x] Every text of `HomePage.tsx` and of each section that it shows comes from `texts()`: buttons, help texts, errors, empty states, titles and texts for a screen reader
- [x] The printed page of a viewing is in the chosen language. A question for the estate agent stays in Danish, with the English beside it in English
- [x] Each converted file stands in the list of the lint rule
- [x] A test shows the home page in Danish

Sentences that the server sends, such as the names of fields and the reasons why a value is unknown, still come in English until m8-18 turns them into keys.
