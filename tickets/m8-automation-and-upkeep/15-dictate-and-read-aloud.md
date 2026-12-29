# 15: Dictate a question, and hear the answer

**What to build:** A microphone in the chat box writes what the user says, and a button below an answer reads it aloud. Both use what the computer or the browser has built in.

**Blocked by:** 14 for the place of the two buttons

**Status:** needs-detail

The browser has the Web Speech API for both, so Boligradar needs no model and no key of its own.

**Read aloud** can stay on the computer. macOS has a Danish voice, "Sara". A voice of the browser says with `localService` whether it runs on the computer. An answer can quote Danish text in an English sentence, so the language can change inside an answer.

**Dictate** is harder. Tried on 29 December 2026 with Chrome 159 on macOS, with `SpeechRecognition.available()`:

| Language | On the computer | With a web service |
|---|---|---|
| Danish | not available | available |
| English, German | after a download | available |

So in Chrome, Danish speech goes to a server of the browser's maker. Safari asks before it sends speech to Apple, and Firefox has no recognition by default. The dictation of macOS itself also works in the text field, without any code.

To decide first:

- Whether speech may leave the computer. A question can name an address or the budget. Proposed: only on the computer. For a language that needs a web service, the page points to the dictation of the computer
- Whether the text goes out at once, or waits for the user. Proposed: it waits, because a wrong number changes the answer
- Whether an answer is read aloud only on a press. Proposed: yes

Then:

- [ ] A button below an answer reads it aloud with a voice on the computer, and the same button stops it
- [ ] Danish quotes are read with a Danish voice. Tables are read as rows, and marks of sources are left out. A doubt is read too
- [ ] Without a fitting voice on the computer, the button is not there, and the help says how to add one
- [ ] The microphone shows clearly that it listens, and stops with a press, with Escape and when the box closes
- [ ] The words appear in the text field while the user speaks, and nothing is sent by itself
- [ ] No sound goes to a web service, unless the user allowed that and the page names the service
- [ ] Both work by keyboard, and a browser without them shows no dead button
- [ ] Tests use an invented voice and an invented recogniser
