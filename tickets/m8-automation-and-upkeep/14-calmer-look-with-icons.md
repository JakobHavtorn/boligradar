# 14: A calmer look, with icons

**What to build:** The chat box and the whole page get a neutral colour scheme with one accent, and the common buttons get icons.

**Blocked by:** `m5-27`

**Status:** ready-for-agent

The user likes two other tools better: an issue tracker with a chat box in the corner, and a chat app. Both have these things in common:

- Neutral greys, near black in the dark scheme. Colour stands only where it means something. The page of today is blue all over (`--sea`, `--land`, `--soft`), with a strong pink for buttons and focus (`--signal`).
- The layers differ by a small step in grey and a thin line.
- The question stands in a bubble at the right. The answer is plain text on the background.
- The place to write is one rounded field. The button to send is a round icon with an arrow up, inside the field.
- Below an answer stand small grey icons, such as copy, without a frame. The time stands beside them.
- A source is a small grey label at the end of the sentence, with its name and not a number.

Decided with the user on 30 December 2026, with a prototype on the branch `prototype/calmer-look` (variant D). It is throwaway code.

- **Colours:** neutral greys, with teal as the one accent in place of pink. Orange stands for warnings only. The light scheme is white and light grey, and the page follows the computer. The map keeps blue water, in a greyer tone.
- **Font:** Inter, in place of Overpass, also on the map.
- **Icons:** an icon alone only for send, stop, copy, read aloud, close and the form of the chat box. Other common buttons have an icon and a word. Rare actions keep their words. The icons come from `lucide-react`.
- **Sidebar:** it takes the place of the bar on top and the bar at the bottom. It holds the searches, the conversations, and Activity, Model, Keys and Keyboard. Collapsed, it shows only icons, and two letters for a search. On hover and on keyboard focus it opens over the page, and nothing below it moves. Kept open, it takes its width from the page.
- **Chat box:** it opens as a box on the page. One button turns it into a column beside the page, and back. The column follows the page. A conversation without a question does not stay in the sidebar.
- **Homes:** they stand left of the map.
- **Widths:** the user can drag the edge of the sidebar, of the homes and of the chat box, also by keyboard. The browser keeps each width. The map keeps at least 240 pixels.
- **Privacy:** the switch is a small button with a lock in the text field, with its state in a word. The name of the provider stands below the field in small grey text.
- **Sources of the homes:** the notes about them fold into one line, so that the homes start higher up.

Then:

- [ ] The colours stand in one place, with a light and a dark value, and the map, the charts and the score use them
- [ ] Text and controls keep the contrast of WCAG AA in both schemes, and no meaning rests on colour alone
- [ ] The chat box has the bubble, the one field, the round button to send and the row of icons
- [ ] While the model answers, the button to send becomes the button to stop
- [ ] All icons come from one set, in one size and line width. No page writes its own SVG
- [ ] An icon without a word has a name for a screen reader, and shows it on hover and focus
- [ ] Each page is looked at in both schemes at 1200 and 400 pixels
- [ ] The look follows ticket `m5-27` for the form of the answers and the sources
- [ ] The sidebar collapses, opens over the page, stays open and changes its width, by mouse and by keyboard. On a phone it is a row on top
- [ ] The chat box changes between a box and a column, and both keep their own width
- [ ] When the map changes its width, it shows all homes again, unless the user moved it
