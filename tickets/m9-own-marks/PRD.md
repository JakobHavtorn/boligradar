# Milestone 9: the user's own marks

## Goal

The user marks the homes that matter, and finds them again. A star makes a home a favourite. A tag of the user's own, such as "View on Saturday" or "Ask about the roof", groups homes in any way.

## Why a milestone of its own

The user asked for it on 31 December 2026. It belongs to no earlier milestone: it is not a source, a register, travel, reading, alerts or upkeep.

## Decisions

- **One mechanism.** A favourite is a tag that always exists and that the user cannot rename or delete. So one store, one filter and one API serve both. The page shows it as a star, not as a tag.
- **Across searches.** A tag belongs to the home, like a note. All searches see it. When two homes turn out to be one, the tags of both stand at the first one, as with notes.
- **A tag outlives the listing.** A home whose listings are gone or sold stays in the database, and so do its tags. The list of a tag shows such a home with its status.
- **A tag never changes the score** and never hides a home. Only the user's own filter does.
- **The term is "tag".** "Label" means the truth that a person states about a text or photos, to measure the model (milestone 5). See `GLOSSARY.md`.

## In scope

- Mark a home as a favourite, and take the mark back
- Create, rename, colour and delete tags; put them on homes and take them off
- See the star and the tags in the list, the table, the map and the page of a home
- Show only the favourites, or only the homes with a tag, also when a limit hides them or they are gone

## Out of scope

| Left out | Reason |
|---|---|
| Alerts for a favourite | Milestone 7 has "followed" homes. It can decide to follow each favourite |
| Tags for each search | The user chose tags across searches |
| Tags that the model suggests | A tag is the user's own judgement |
| Tags shared between two people | There is no sign-in. Assessments (`m8-10`) prepare for two copies of the database |

## Done when

- The user stars a home in one key press, from the list, the map or the page of a home.
- The user finds all favourites in one step, also those that are gone or that a limit hides.
- A tag survives a new collection, the combination of two homes, and a backup and its restore.

## Tickets

```mermaid
flowchart LR
    t1["01 Favourites and tags"] --> t2["02 Find homes by tag"]
```
