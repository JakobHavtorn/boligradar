# 14: A calmer look, with icons

**What to build:** The chat box and the whole page get a neutral colour scheme with one accent, and the common buttons get icons.

**Blocked by:** none

**Status:** needs-detail

The user likes two other tools better: an issue tracker with a chat box in the corner, and a chat app. Both have these things in common:

- Neutral greys, near black in the dark scheme. Colour stands only where it means something. The page of today is blue all over (`--sea`, `--land`, `--soft`), with a strong pink for buttons and focus (`--signal`).
- The layers differ by a small step in grey and a thin line.
- The question stands in a bubble at the right. The answer is plain text on the background.
- The place to write is one rounded field. The button to send is a round icon with an arrow up, inside the field.
- Below an answer stand small grey icons, such as copy, without a frame. The time stands beside them.
- A source is a small grey label at the end of the sentence, with its name and not a number.

To decide first, with the user, and with a prototype (`prototype` skill) of the chat box and of the page:

- The accent colour, and whether the map keeps its blue water
- The light scheme, because both examples are dark
- Whether the font stays
- Which buttons become an icon alone, which get an icon and a word, and which stay words
- Where the switch "The model may see what you entered" and the name of the provider go, so that they stay in sight
- The source of the icons: a small library, or our own SVG files

Then:

- [ ] The colours stand in one place, with a light and a dark value, and the map, the charts and the score use them
- [ ] Text and controls keep the contrast of WCAG AA in both schemes, and no meaning rests on colour alone
- [ ] The chat box has the bubble, the one field, the round button to send and the row of icons
- [ ] While the model answers, the button to send becomes the button to stop
- [ ] All icons come from one set, in one size and line width. No page writes its own SVG
- [ ] An icon without a word has a name for a screen reader, and shows it on hover and focus
- [ ] Each page is looked at in both schemes at 1200 and 400 pixels
- [ ] The look follows ticket `m5-27` for the form of the answers and the sources
