# 25: A chat box at the bottom of each page

**What to build:** A bar at the bottom of the window with a chat box that opens above it. The user asks about a home or a search from everywhere, and reads the page at the same time.

**Blocked by:** m8-07

**Status:** done

Today "Ask about this home" is a part of the page of a home, and "Ask about these homes" is a closed part of the list. The user must scroll to it, and cannot see the page and the answer together.

The server is ready for it: it keeps one conversation for each home in a search and one for each search, it answers in several at once, and an answer goes on when the user leaves the page. So this is mostly a change of the page.

```text
| the page                                    +----------------------------+
|                                             | Prøvevej 5         _  []  x |
|                                             | question, answer, photo    |
|                                             | [ Ask about Prøvevej 5   ] |
+---------------------------------------------+----------------------------+
| Activity: 2 running        Prøvevej 5 (new answer) | Hus i Prøvested | Ask |
```

What a conversation is about must never be in doubt:

- The title is the address of the home, or the name of the search.
- "Ask" opens the conversation about what the page shows: the home, or the search.
- The box stays with its home when the user goes to another one. It then says so, and one press opens the conversation about the home on the page. A question never changes its subject by itself.

- [x] The bar stands on every page that belongs to a search. "Activity" moves into it from the top
- [x] The box opens above the bar at the right, about 400 px wide. It can be made small, large and closed. It comes back as it was after a reload
- [x] Each open conversation has a place in the bar, with a sign while the model answers and when a new answer waits. More than fit go in a menu
- [x] An answer links to the part of the page that it rests on. The page scrolls there, and the box stays open. The link of another home opens that home
- [x] A question for the agent, a fact to save, a photo, homes to pick and each doubt work as they do today
- [x] The switch for private data and the name of the provider stay beside the box for the question
- [x] The two old places for questions are gone. "Prepare a viewing" stays on the page of the home
- [x] When the model is off, the box says so and opens "Model"
- [x] The box is a part of the page, not a window on top of it. A click on the page leaves it open, and the page stays in use. Only its own controls and its place in the bar open and close it
- [x] A key opens the box, Escape makes it small, and the focus goes back to where it was. A screen reader hears a new answer once. The keys of the page, such as `j` and `x`, do nothing while the user types
- [x] On a narrow window, the box fills the window, and the bar does not hide the end of the page
- [x] The box does not cover the buttons of the maps, and the page can scroll far enough to show all that is under it

## Decisions

- A large box stands beside the page, which gets narrower. So it never covers a map.
- In a narrow window, a link of an answer makes the box small, because the box fills the window and would hide the page.
- "Activity" also stands in the bar when there is no search yet.
- Each tab of the browser has its own open conversations. So one tab never changes what another one asks about.
