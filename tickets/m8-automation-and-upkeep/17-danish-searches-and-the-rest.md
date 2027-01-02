# 17: The rest of the page in English and Danish

**What to build:** Every text of the other pages comes from `web/src/texts`: the searches and their editor, the list of homes, the map, the windows and the chats. Then the lint rule covers all of `web/src`.

**Blocked by:** m8-09

**Status:** done

ADR 0001 says how. Do it in parts if one PR gets too big, one area at a time.

- [x] Every text of the search editor, the list of homes, the map, the windows and the chats comes from `texts()`
- [x] The lint rule in `web/eslint.config.js` covers all of `web/src`, with no list. CI fails when a text stands in a component by itself
      (the rule now takes `src/**/*.{ts,tsx}` and leaves out `**/*.test.*` and `src/test/`. It could cover all of `src` once the texts of m8-16 were in the stack under this ticket.)
- [x] A test shows each of these pages in Danish
