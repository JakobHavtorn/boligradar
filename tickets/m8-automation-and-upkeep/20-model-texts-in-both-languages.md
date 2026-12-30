# 20: All that the model writes follows the language

**What to build:** The readings of texts and documents and their remarks are in the chosen language. The checks of the quotes and the numbers work in both languages.

**Blocked by:** m8-09

**Status:** ready-for-agent

m8-09 did answers, viewings and suggestions. The readings in `extraction/reading.py` and `extraction/documents.py` still write their remarks in English.

- [ ] New remarks of a reading are in the chosen language. A remark from before keeps its language
- [ ] A quote carries `lang="da"` on the page, also inside an English answer
- [ ] The check of the quotes and of the numbers passes for a Danish answer and an English one, with invented homes
- [ ] The question for the estate agent of an answer stays in Danish. On an English page, the English stands beside it, as in a viewing
