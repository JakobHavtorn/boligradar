# 15: Dictate a question, and hear the answer

**What to build:** A button below an answer reads it aloud with a voice of the computer. The user dictates a question with the dictation of the computer, and the chat box works well with it.

**Blocked by:** 14 for the place of the button

**Status:** needs-detail

The browser has the Web Speech API, so Boligradar needs no model and no key of its own.

**Read aloud** can stay on the computer. macOS has a Danish voice, "Sara". A voice of the browser says with `localService` whether it runs on the computer. An answer can quote Danish text in an English sentence, so the language can change inside an answer.

**Dictate** with the browser is harder. Tried on 29 December 2026 with Chrome 159 on macOS, with `SpeechRecognition.available()`:

| Language | On the computer | With a web service |
|---|---|---|
| Danish | not available | available |
| English, German | after a download | available |

So in Chrome, Danish speech goes to a server of the browser's maker. Safari asks before it sends speech to Apple, and Firefox has no recognition by default.

The dictation of macOS types into any text field, and the user already uses it, with a double press on Cmd. So a microphone of our own adds little, and in Danish it is worse for privacy.

To decide first:

- Whether the chat box gets a microphone of its own. Proposed: no. A page cannot start the dictation of macOS, so the button could only use the recognition of the browser
- Whether an answer is read aloud only on a press. Proposed: yes

Then:

- [ ] A button below an answer reads it aloud with a voice on the computer, and the same button stops it
- [ ] Danish quotes are read with a Danish voice. Tables are read as rows, and marks of sources are left out. A doubt is read too
- [ ] Without a fitting voice on the computer, the button is not there, and the help says how to add one
- [ ] Dictation with macOS works in the text field: the field grows with the text, no shortcut of the page reacts, and nothing is sent before Enter or a press. Tried by hand, in Danish and in English
- [ ] The help of the text field says how to start the dictation of the computer
- [ ] The button works by keyboard, and a browser without speech shows no dead button
- [ ] Tests use an invented voice
