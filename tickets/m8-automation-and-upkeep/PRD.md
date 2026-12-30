# Milestone 8: automation and upkeep

## Goal

Boligradar looks after itself. The user's data is safe, the homes stay fresh, and the user starts the tool like any other program.

## Why a milestone of its own

These tickets came up on 28 December 2026, when the milestones 1 and 2 were accepted and 3 to 6 were in open PRs. They change the tool as a whole and belong to none of those. So a finished milestone stays finished.

Tickets that extend one feature stay with their milestone, such as school districts (`m4-13`), fetching local plans (`m5-20`) and reports with fewer steps (`m5-21`). The acceptance of those milestones does not wait for them.

## In scope

- Backups of the user's data, and a way back
- One page for all keys, with warnings before a key ends
- A pause between requests that varies
- Collecting by itself when the homes are more than 6 hours old
- A choice of the account that runs the model
- The whole site and the answers of the model in English or Danish
- One calm look with icons, and speech in the chat box
- An icon and a window of its own, and a start when the user signs in

## Out of scope

| Left out | Reason |
|---|---|
| Collecting while the computer sleeps or is off | Alerts (milestone 7) decide which computer stays on |
| Hosting, and use from a phone or a second computer | An open question in the spec, because of the budget and the searches |
| Electron or Tauri | Ticket 05 has the reason |

## Done when

- The user can lose or damage the database and go back to a copy that is at most a day old, counted in days when the tool ran.
- A tool that runs for a week keeps its homes fresh without a press of a button.
- The user can add a key, and learns 30 days ahead when one ends, without a file by hand.
- After the first setup, the user needs no terminal.

## Tickets

```mermaid
flowchart LR
    t1["01 Backup"] --> t2["02 Keys page"]
    t3["03 Vary the pause"]
    t4["04 Collect after 6 hours"]
    t2 --> t5["05 Installable app"]
    t2 --> t6["06 Choose the account"]
    t7["07 Review the home page"]
    t8["08 Show all that runs"]
    t10["10 Assessments with a name"]
    t7 --> t9["09 English and Danish"]
    t14["14 A calmer look, with icons"] --> t15["15 Dictate and read aloud"]
    t9 --> t16["16 Home page in two languages"]
    t9 --> t17["17 The rest in two languages"]
    t9 --> t18["18 Keys from the server"]
    t18 --> t19["19 Stored sentences"]
    t9 --> t20["20 Model texts in the language"]
    t16 --> t21["21 Browser tests in Danish"]
    t17 --> t21
    t18 --> t21
```

Order that the user chose: 01, 02, then `m5-20`, then 05. 03 and 04 are small and can come between them. Only 01 can start before the PRs of milestones 3 to 6 are merged.
