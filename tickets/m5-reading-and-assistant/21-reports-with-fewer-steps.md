# 21: Get reports in with fewer steps

**What to build:** The user asks for the reports of a home with one click, saves the files, and confirms which home they belong to.

**Blocked by:** m5-08, m5-19

**Status:** done, apart from the last point. It needs one real report of each kind. The user chose this way on 28 December 2026

Asking:

- [x] The page of a home has "Get the reports". It opens the page of the agent
- [x] When the page of the agent states an email address, there is also an email in Danish with the address and the case number of the home. It opens in the user's own mail program. The tool sends nothing

Receiving:

- [x] The user can choose one folder to watch. It is off until then, and the tool never changes or deletes a file there
- [x] Code reads page 1 of each new PDF file on this computer. It suggests the home and the kind of report, by address and parcel
- [x] The user confirms each file before it is added. When nothing fits, the user picks the home or ignores the file. An ignored file is not shown again
- [x] An apartment and its common property have reports of their own, so the page asks which one it is
- [x] The report whose period starts last counts, and the page shows the period
- [x] No file goes to a model by itself. The button "Read" stays, with consent and the daily limit as before

  Since m5-22, a model that is on reads each added document by itself, within the daily limit. So a file of the folder goes to a model only after the user adds it to a home. Before that, only code reads its page 1.
- [x] Tests use invented reports
- [ ] Somebody has tried one real report of each kind, and written here whether code can read page 1. When it cannot, the user picks the home by hand. No real report enters this repository

## How it works

- **The email address** comes from the first `mailto:` link on the page of the agent. Each reader stores it with the listing.
- **Page 1** is read by `boligradar.reports`. It finds the kind by the words "elinstallationsrapport" and "tilstandsrapport", and the period as the first two dates after "gyldig" or "periode". It finds the home by street, house number and postcode, or else by parcel number and ejerlav. We have seen no real report, so these forms are guesses from the official example. When nothing fits, the user picks the home.
- **The folder** is read when the page asks, which is each minute while the page is open. A file with a new size or time counts as a new file. The tool keeps a copy of a file that the user adds.
