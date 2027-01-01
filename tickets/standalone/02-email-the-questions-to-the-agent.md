# 02: Draft an email to the agent with the open questions

**What to build:** Below "Questions for the agent" on the page of a home, a link "Write to the agent" opens an email in the user's own mail program. The email lists the questions that are not answered yet. Boligradar sends nothing.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The household collects questions for the agent: its own, those that the model suggests after a reading, and those of "Prepare a viewing" (m5-14). Today the user copies them into an email by hand, one at a time. The page can draft that email in one press.

## What we have

- `NoteSection.tsx` lists the questions (`Notes.questions`: `text`, `is_answered`). Questions of the model are in Danish. Questions that the user types can be in any language.
- `DocumentSection.tsx` `AskForReports` already drafts a Danish email to the agent with a `mailto:` link: the address and case number of the listing, a greeting, and "Venlig hilsen". The page says: "Boligradar sends nothing."
- `house.listing.email` and `house.listing.case_number` come from the agent's own listing. The email is missing when the page states none.

## Design

- One function builds the `mailto:` link for both drafts, so that the reports and the questions write the same way. Move it out of `DocumentSection.tsx` to a module of its own, with a test.
- Subject: `Spørgsmål til <street>, <postcode> <city>`, with ` (sag <case number>)` when known.
- Body, in Danish: "Hej", a line that names the home, the open questions as a numbered list in the order of the page, and "Venlig hilsen". The user writes the name in the mail program. Answered questions stay out.
- Without an email address, the link is still there with an empty "To". The note says that the agent's page states no address.
- Without open questions, the link is not there.
- A `mailto:` link can be too long for some mail programs. Beside the link, a "Copy" button puts the subject and body on the clipboard.
- The privacy switch of m5-10 does not matter here: the user sees the email and sends it.

## Acceptance criteria

- [ ] "Write to the agent" below the questions opens a Danish email to the agent of the listing, with the open questions as a numbered list
- [ ] Answered questions are not in the email. Without open questions there is no link
- [ ] Without the agent's email address, the email has no recipient, and the note says why
- [ ] "Copy" puts the subject and the body on the clipboard, and the page says that it did
- [ ] The reports and the questions build their emails with the same function, and a test covers the link: encoding of spaces, line breaks and "æøå"
- [ ] The page says that Boligradar sends nothing
- [ ] Links and the button work by keyboard
- [ ] Tests use invented homes and addresses
