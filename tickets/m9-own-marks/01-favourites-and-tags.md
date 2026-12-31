# 01: Favourites and tags

**What to build:** The user stars a home and puts tags of their own on it. The star and the tags show wherever the home shows. A favourite is a tag that always exists, so one store serves both. See the decisions in the PRD.

**Blocked by:** None

**Status:** done

- [x] A new migration adds the tags and the tags of each home. The tag "Favourite" exists from the start, and the user cannot rename or delete it
- [x] A tag has a name and one of six colours, at the top of `styles.css`. Orange stays for warnings. Two tags cannot have the same name, without regard to case
- [x] The user creates, renames, recolours and deletes a tag. Deleting a tag that homes have asks first, and says how many
- [x] The page of a home has a star beside "Pick to compare", and a row of its tags below the address with a field to add one. The field offers the existing tags, and a new name creates a tag
- [x] The list and the table show the star and the tags of each home. The map marks a favourite
- [x] The key `f` stars or unstars the home with focus, in the list, the table and the page of a home. `?` names it
- [x] Tags belong to the home in all searches. A combined home shows the tags of all its homes, and a change goes to the first one, as with notes
- [x] A home that is gone or sold keeps its tags, and the page shows its status beside them
- [x] Tags never change the score, the order or the red flags
- [x] The backup holds the tags, and a restore brings them back
- [x] The page names both in English and Danish: "Favourite" / "Favorit", "Tag" / "Etiket"
- [x] Tests with invented homes cover the store, the API, combined homes and a home that goes gone. The page is tested by keyboard

The tags live in `app`, in a store of their own next to `note_store.py`. Nothing in `search` reads them, so the score cannot use them.

Found while building:

- The star stands beside "Pick to compare" and not beside the address, because both act on the home and share the key pattern (`x`, `f`).
- The page asks for all tags with one request (`GET /api/tags`) and joins them with the list itself. So a star never makes the server evaluate the search again, which can take seconds (see `m8-23`).
- The class of a tag is `own-tag`, because `tag` already styles the news of a home.
