# The page holds every text in English and Danish, and the server chooses no language

The user chooses English or Danish (m8-09). The page holds each of its texts in both languages, in two typed objects: `web/src/texts/en.ts` and `web/src/texts/da.ts`. The type of `da` is the type of `en`, so a missing text fails the type check. A text with values is a function. We use no library: the page has two languages and no plural rules beyond "one" and "more", and a plain object gives the type check for free.

A sentence of the server goes to the page as a key with its values, and the page writes it in the chosen language. So a change of language needs no restart, and a sentence stored before the change is never in the wrong language. The server stores the choice, because a model also writes in it when no page is open: answers, viewings and suggestions.

Until the user chooses, the page takes the language of the browser when it is Danish or English, and English otherwise. A change renders the page again from the start. The data of the server stays in the cache, so nothing loads again.

## Considered options

- **A language with each request, and the server writes the sentence.** Simpler for the server, but each stored sentence keeps the language of the day that it was made, and a change needs every query to load again.
- **A library such as i18next or FormatJS.** Gives plural rules and a format for translators. We have neither need, and it checks a missing text at run time only.

## Consequences

- Numbers keep the Danish format in both languages. Dates, months and lists follow the language.
- A text that the model wrote keeps its language. The page never pays a model to translate it.
- Quotes stay exactly as in the source. A question for the estate agent stays in Danish.
- The work goes in parts. A lint rule lists the files that take all their words from `texts`, and the list grows until it is all of `web/src`.
