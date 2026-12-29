# 09: Choose English or Danish

**What to build:** The user chooses English or Danish at the top of the page. The whole site and all that the model writes are then in that language.

**Blocked by:** m8-07, because the review of the home page changes, moves and removes many of the texts

**Status:** ready-for-agent

Today the page is in English with Danish number format, and an answer of the model follows the language of the question. The texts come from three places:

- The page itself: about 90 components in `web/src`, and the dates and lists in `format.ts`.
- The server: names of fields, reasons why a value is unknown, warnings, lines of an estimate, notes of the registers, and errors. These sentences stand in many Python files, and some are stored in the database.
- The model: answers, viewings, suggestions for a search, and the remarks that a reading gives.

To decide first, in an ADR:

- Who translates the sentences of the server? Recommended: the server sends a key with its values, and the page has the text in both languages. Then the choice needs no restart, and a stored sentence is never in the wrong language. The other way is a language with each request.
- Which library holds the texts of the page, or none? A missing text must be a fault of the type check, and not a surprise on the page.
- What does a new user get? Recommended: the language of the browser, and English when it is neither of the two.

Then:

- [ ] The choice stands at the top, works by keyboard, holds after a restart and changes the page at once
- [ ] Every text of the page is in the chosen language: buttons, help texts, errors, empty states, titles, texts for a screen reader, the printed page of a viewing, and `lang` of the document
- [ ] Every sentence of the server that the page shows is too, also those stored before the change
- [ ] Dates, months and lists follow the language. Numbers keep the Danish format in both
- [ ] New answers, viewings and suggestions of the model are in the chosen language, whatever the language of the question
- [ ] An answer from before keeps its language, and the page does not pay a model to translate it
- [ ] Quotes stay exactly as they are in the source, and carry `lang="da"`. The check of the quotes and numbers works in both languages
- [ ] Questions for the estate agent are always in Danish. In English, the translation stands beside them, as in a viewing
- [ ] What the household writes, such as notes and names of searches, is never translated
- [ ] The glossary has one Danish term for each English one, such as "owner cost" and "ejerudgift". Both languages use it
- [ ] CI fails when a text is missing in one of the languages, or stands in a component by itself
- [ ] The browser tests go through the main pages in Danish once, also on a narrow window, because Danish words are longer
- [ ] "Language" in `SPEC.md` says the new rule

The commands in the terminal and the notes in the settings file stay in English.
