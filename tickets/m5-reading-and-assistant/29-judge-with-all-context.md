# 29: Judge the state of a home with all that we know

**What to build:** The model judges "State of the kitchen", "State of the bathroom", "Finish" and the other facts that it sees in photos with all that we know about the home, not with the photos alone. It gets the text, the facts from the text and the facts of the reports. It weighs them all before it answers.

**Blocked by:** None

**Status:** done

## Why

A real house from 1961 shows "State of the bathroom: Dated" beside "Bathroom renewed: 2015". In the photos, the bathroom looks well kept and modern, so "Good" fits better. "New" would not fit, because the bathroom is ten years old.

The cause is in the code, not in the model:

- The photos come after the text (`ReadingDesk._look_at_photos`), but they get only `known_fields(home)`: the type, the area, the rooms, the floors, the build year and parking. The photo model never sees the listing text or the facts that the model read in it, such as `bathroom_year`.
- `_SYSTEM` in `extraction/photos.py` says: "Do not use what you know about the place, the period or homes in general." So the build year can pull a renewed room towards "Dated".
- "New" means "at most five years old" (`_STATES` in `facts.py`). A photo cannot show the age, but the text often states it.
- The answer has a value, a photo number and a confidence, and nothing more. The model has no room to weigh what it sees against what it knows.

All facts from photos are already asked in one session (`look_at_photos`). That stays: the kitchen, the bathroom and the finish are judged together, so that they agree.

## Acceptance criteria

- [x] The question about the photos also holds the listing text and every fact that is known before it: the fields, the facts from the text with their quotes, and the facts of reports, such as the year of a new roof. The text is cut to a fixed length, and the cut is measured, not guessed. Of 780 real texts, 99% had fewer than 6,743 characters and the longest had 7,440, so the cut is 8,000
- [x] The rules say how to weigh them: a year from the text says how old a room is, and the photos say how it looks. A room renewed less than five years ago is "New" unless a photo shows damage. A room renewed later can be "Good", "Dated" or "Worn" by the photos. The build year alone says nothing about a renewed room
- [x] A fact from the photos may rest on the text too. Then it names its quote, and code checks the quote as for the facts of the text. A fact still needs a photo number
- [x] The harness lets a question ask the model to reason before it answers: `--effort high` in Claude Code. The photo question uses it. opencode has no setting of its own for this: it sets the reasoning by a variant of the model (`provider/model#high`), and each model has other variants. So the user chooses the variant with the model, and the harness says so. The reasoning never leaves the harness: it is not in the answer, not stored, and not shown. The answer has room for numbers, fixed words and quotes, and code drops a quote that is not in the text. So it cannot describe a person
- [x] When a judged state and a year disagree, the page shows both, as with other values that differ: such as "Dated" beside a renewal less than 15 years ago, or "New" beside a renewal more than five years ago
- [x] `PROMPT_VERSION` in `extraction/photos.py` goes up, so that the measurement of `m5-16` keeps the old and the new answers apart. The homes that were read before are read again only when the user asks, or when the automatic reading reaches them
- [x] A test with an invented home: built in 1961, a text that says "badeværelset er renoveret i 2015", and photos of a modern bathroom. The question to the model holds the year and the text, and the answer "Good" is kept
- [x] A test that a quote that is not in the text takes the fact away, as for the facts of the text
- [ ] A trial with the labels of `m5-16` shows that the facts that photos judge are at least as accurate as before, and the PR states the numbers and the extra cost per home. **Not done:** on 31 December 2026 the data folder had no labels and no trials. Run the trial when there are labels
- [x] The spec ("Fields first, then the model") says that a fact from photos is judged with all that we know

Found while writing: the facts that photos judge are listed with `_seen` in `facts.py`, and `in_text=False` keeps them out of the reading of the text. That stays: the text gives the years, and the photos give the state.
