# 04: Read the text and the photos together, with evidence from every source

**What to build:** One model task reads the listing texts and the photos of a home together. Each fact rests on a list of evidence: quotes from a text, numbers of photos, and findings of the reports. This task replaces the text reading (`extraction/reading.py`) and the photo reading (`extraction/photos.py`). The reading of documents stays a task of its own. The model gets up to 40 photos. Local plans stay out. The "Reports" page gets a default folder and a "Select" button.

**Blocked by:** None

**Status:** done

## Why

Today the model reads a home in three tasks: the text, the photos, and the documents. Since m5-29, the photo task gets the text facts and the report findings as context, and its rules tell it to weigh them. That causes three problems:

- **The order:** the photo task needs the text facts first, so it depends on the text task.
- **Stale context:** `PhotoDesk.unseen` looks again only for a new prompt version, changed photo addresses, or new facts to ask. A report saved after the first look, or a changed text fact, never reaches the photos.
- **Unfair labels:** the person labels "what the photos show, also when you know better", but the model sees the text and the findings too. A right answer such as "New, the text says *nyt bad 2023*" counts as wrong against a label of "Good".

One task that sees the text and the photos at once has no order, one label per fact, and evidence that shows what each fact rests on.

## Why the documents stay apart

- A report can have up to 200 pages, read 12 pages or 30,000 characters at a time. It does not fit in one question with the text and 40 photos.
- Reports arrive later: the user saves them by hand. A new report must not make the model read a long document again.
- A document gives findings: page, topic, grade and quote. These are remarks, not answers to fact questions.
- Pictures of document pages need the user's consent, and a document can name people.

So the reading of documents (`extraction/documents.py`) stays as it is. Its checked findings become evidence that the new task can cite.

## Local plans stay out

A local plan is a document of the kind `plan`, and `plan_fetcher.py` adds it by itself. Its findings are rules: what may be built on the plot, such as floors, height or roof. A rule says nothing about what the home is, or its state. "Roofs must have red tiles" is no evidence that this roof has red tiles, or that it is in good repair.

- The new task cites findings of the documents about this home only: `condition`, `electrical`, `energy` and `association`. Never `plan`.
- The rules of a local plan keep their own place on the page of a home.
- This also fixes the reading of today. `known_for_photos` gives the photo task up to 40 findings of all documents, as "The plan report, …". In one real data folder, all 148 documents were local plans, so the photo task got rules only. Until the new task replaces it, `known_for_photos` leaves out plans, and names each finding by its kind of document.

## Design

### Inputs

- The texts of all listings of the home, each with an id, such as `text:danbolig`. A quote names its text.
- Up to 40 photos, chosen by `choose()`, each with its number. Keep the size that `photo_files.py` uses: 1024 px on the long side, floor plans 1536 px, JPEG quality 82. At about 925 tokens a photo, 40 photos are about 37,000 tokens. Claude sends all of it to the model unscaled, below its own limit of 1,568 px.
- The findings of the home's documents, each with a short id, such as `finding:7`, and with its document, page, topic, grade and quote.
- The fields that help to understand the home: `known_fields()` as today, and the corrections of the household.
- The fact questions for this home type, and the household's own questions.

### Output

For each fact: a value, a confidence, and a list of evidence. One piece of evidence is one of:

- `{"text": "<id>", "quote": "<exact passage>"}`
- `{"photo": <number>}`
- `{"finding": "<id>"}`

And also:

- **Conflicts:** a fact whose sources disagree, such as "the text says renewed in 2015, photo 5 looks dated", with the evidence on each side. This replaces `does_not_fit` of m5-29. The model states the conflict. Code does not guess it.
- The photos that are not real, as today (`not_real`).
- Garages and carports, as the text task gives them today.
- Up to 6 questions for the agent, in Danish.

### What code checks

- Each quote is in its text (`find_quote`). A number or a year is in its quote (`holds_number`), as today.
- Each photo number was among the photos sent, and is not one of `not_real`.
- Each finding id exists, and belongs to a document of this home.
- Each value fits its fact (`fits`).
- A fact needs at least one piece of evidence that passes. Drop the evidence that fails. A fact without evidence left is "unverified".
- Ask again about rejected facts, as `read_text` does today: at most two more tries.

### When it runs again

A reading stores a fingerprint of all its inputs: the prompt version, the texts, the photo addresses, the finding ids and the fact questions. A changed fingerprint makes the reading old. A new report gives new findings, so the home is read again, within the daily limit of homes. The reading of the report itself does not run again.

### Reports add detail and certainty

The new task judges each fact from the text and the photos, as today, also when the home has no report. A report never is a condition for a fact. When a report is there, its findings add evidence, and a fact can change or become more certain.

- **Which facts a report can inform:** each fact says whether a text can state it (`in_text`) and a photo can show it (`in_photos`). Add a third: `in_reports`, the kinds of report and their topics that bear on the fact. For example Overall condition, the state of the roof, the kitchen, the bathroom, the windows and the outer walls, damp, and the installations. The model gets the findings of a report as evidence only for these facts.
- **New definitions:** Overall condition becomes "the condition of the whole home, as the text, the photos and the reports show it". The same for each fact with `in_reports`.
- **Weighing:** a condition report is an inspection by a professional, and the text of an agent sells the home. So a graded remark outweighs praise in a text. "Newly renovated" in the text against a critical remark on the roof gives a conflict, and no "Renovated".
- **The date of a report:** a report shows the home on its date. The findings go in with that date. A roof that a text or a photo shows renewed after the date of the report counts.
- **Certainty on the page:** a fact with a finding among its evidence says so, such as "Also in the condition report, page 12". `measure` counts such facts apart, so we see whether reports make the facts more right.

### The state of the electrical installations

A new fact, `electrical_state`, "State of the electrical installations", that only a read electrical report gives. No text and no photo can state it: `in_text` and `in_photos` are off.

- **Code sets it, not the model,** from the graded findings of the current electrical report. The document reading has already checked each grade against its page, and the grades of `_ELECTRICAL` in `documents.py` have a fixed order:
  - "Risk of fire or shock": a finding with a grade that `is_most_serious`, such as red (fire), yellow (shock) or K3.
  - "Remarks": else a finding with the grade Examine, Unlawful, K2 or K1.
  - "No remarks": else, but only when the model read every page of the report. A page that was not read keeps the fact unknown: unknown is not "no".
- **Without a read electrical report, the fact is unknown,** and the page says "Add the electrical report". A search can have a limit or a wish on it, like on any fact, and the rules for unknown values apply.
- **The evidence is the findings.** The page of the home shows the fact with the findings and their pages.
- The condition report has no such fact. Its findings feed the facts of the home as above.

### Storage and the page

- A new migration adds the table of the new readings. The old tables `readings` and `photo_readings` stay until the new reading covers all homes. A later migration removes them.
- `facts` of a home come from the new reading. A fact shows its evidence on the page: the quote in the text, the photo as a small picture that opens, and the finding with its page.
- The conflict list takes the place of "does not fit" in `HomeFacts.tsx`.
- A prompt version change reads all homes again. Say so in the PR: with about 800 homes and 50 a day, that takes about two weeks.

### Measuring and labels

- The label page shows one part per home: the texts, the photos and the findings together, and one answer per fact. The instruction follows the rules of the model: weigh all of it.
- `boligradar measure` compares one label per fact with the new reading. It counts by the kind of evidence too: facts from text only, from photos only, from both, and with a finding.
- Labels of the old text and photo parts no longer count. The page says so, and offers the home for a new label.

### Settings

- `photos_per_home`: the default and the highest value become 40 (`settings.py`, `le=30` today).

## The folder of reports

The reports are the input of the new task, so the way to add them gets easier too. Today the "Reports" page (`ReportsDialog.tsx`) has a text box for the folder. It is empty, with the placeholder `~/Downloads/Reports`, and the server refuses a folder that is not there.

- **Default folder:** the box holds `~/Downloads/boligradar-reports` until the user chooses another. "Watch" works at once: when the default folder is not there, the server makes it, and the page says so. The server makes no folder other than the default.
- **Select:** a "Select" button beside the box opens the folder window of the system, and puts the chosen path in the box. A browser cannot give a path, and Safari has no folder picker. So the server opens the window, on the same computer: `osascript -e 'POSIX path of (choose folder)'` on macOS, and `zenity --file-selection --directory` or `kdialog --getexistingdirectory` on Linux. Without any of these, the button is not there, and the box still works.
- An API path such as `POST /api/reports/folder/choose` opens the window and gives the path, or nothing when the user cancels. It answers only requests from this computer, as all paths do. It waits while the window is open, and at most 5 minutes.
- Under `autostart`, the window must come to the front. Check it on macOS with the LaunchAgent, and on Linux with the systemd service.

## Acceptance criteria

- [x] One task reads the texts and up to 40 photos of a home, with the findings of its documents as evidence. It replaces `read_text` and `look_at_photos`
- [x] Each fact has a list of evidence: text quotes, photo numbers and finding ids, in any mix
- [x] Code checks each piece of evidence, drops what fails, and keeps a fact only with evidence that passes. Rejected facts get at most two more tries
- [x] The answer lists conflicts between sources, and the page shows them in place of "does not fit"
- [x] A reading goes old when its fingerprint changes. A new report makes the home be read again, without reading the report again
- [x] The reading of documents does not change
- [x] `photos_per_home` defaults to 40 and allows at most 40
- [x] The page shows the evidence of each fact
- [x] The label page has one part per home with all sources, and its instruction matches the rules of the model
- [x] `measure` compares one label per fact, and counts by the kind of evidence
- [x] The orders test (`extraction/orders.py`) runs on the new task, with orders in the text and in a photo caption
- [x] Each fact is judged without a report too. A fact with `in_reports` also gets the findings of those reports as evidence, and a graded remark outweighs praise in a text
- [x] Overall condition and the other facts with `in_reports` have new definitions that name the reports
- [x] The page says when a report supports a fact, with its page. `measure` counts such facts apart
- [x] `electrical_state` comes from the graded findings of a read electrical report, set by code. It stays unknown without that report, and when a page of it was not read
- [x] The new task never cites a finding of a local plan. Until it lands, `known_for_photos` leaves plans out, and names each finding by its kind
- [x] The "Reports" page has `~/Downloads/boligradar-reports` in the box by default. "Watch" works without a change, and makes that folder when it is not there
- [x] "Select" opens the folder window of the system on macOS and on Linux, and puts the chosen path in the box. Cancel changes nothing. Without a picker program, the button is not there
- [ ] The folder window comes to the front, also when Boligradar runs under `autostart`
  - The picker asks "System Events" to activate, which brings its window to the front, but
    checking that under a real LaunchAgent needs a person at the screen; no invented test can see it.
- [x] The spec describes the new task, and the glossary its terms. The model still never supplies price, area, build year, distance, travel time or cost
- [x] Tests use invented homes, texts, photos and reports
