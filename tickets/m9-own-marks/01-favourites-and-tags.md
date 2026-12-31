# 01: Favourites and tags

**What to build:** The user stars a home and puts tags of their own on it. The star and the tags show wherever the home shows. A favourite is a tag that always exists, so one store serves both. See the decisions in the PRD.

**Blocked by:** None

**Status:** ready-for-agent

- [ ] A new migration adds the tags and the tags of each home. The tag "Favourite" exists from the start, and the user cannot rename or delete it
- [ ] A tag has a name and one of a few colours from `styles.css`. Two tags cannot have the same name, without regard to case
- [ ] The user creates, renames, recolours and deletes a tag. Deleting a tag that homes have asks first, and says how many
- [ ] The page of a home has a star beside the address, and a row of its tags with a field to add one. The field offers the existing tags, and a new name creates a tag
- [ ] The list and the table show the star and the tags of each home. The map marks a favourite
- [ ] The key `f` stars or unstars the home with focus, in the list, the table and the page of a home. `?` names it
- [ ] Tags belong to the home in all searches. A combined home shows the tags of all its homes, and a change goes to the first one, as with notes
- [ ] A home that is gone or sold keeps its tags, and the page shows its status beside them
- [ ] Tags never change the score, the order or the red flags
- [ ] The backup holds the tags, and a restore brings them back
- [ ] The page names both in English and Danish: "Favourite" / "Favorit", "Tag" / "Etiket"
- [ ] Tests with invented homes cover the store, the API, combined homes and a home that goes gone. The page is tested by keyboard

The tags live in `app`, in a store of their own next to `note_store.py`. Nothing in `search` reads them, so the score cannot use them.
