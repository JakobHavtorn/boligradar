# 05: Suggest matching tags while the user types

**What to build:** The field "Add a tag" on a home shows a list of the tags that match what the user has typed, as they type. The match is fuzzy: it forgives case, accents, a missing letter and a typo. The user picks a tag by keyboard or pointer, or makes a new one.

**Blocked by:** None

**Status:** done

## Why

`TagRow` in `TagControls.tsx` gives the field a `<datalist>`. Each browser shows it in its own way. Chrome matches a part of a name, Safari shows the list late and small, and none matches a typo. The list cannot show the colour of a tag, and it offers no way to make a new one. With many tags, the user types a new tag by mistake, such as "Have" beside "Haven".

## Design

- **A combobox of our own,** by the WAI-ARIA pattern "combobox with a list": the field has `role="combobox"`, `aria-expanded`, `aria-controls` and `aria-activedescendant`. The list has `role="listbox"`, and each tag has `role="option"`. No library.
- **When it opens:** on focus it shows all tags that the home does not have yet, most used first. It shows at most 8, and the list scrolls for more. It filters on each key press.
- **Matching:** one pure function in a module of its own, such as `web/src/tagMatch.ts`, with tests. It compares names in lower case and without accents, but "æ", "ø" and "å" stay letters of their own. It ranks the matches in this order:
  1. the name starts with the typed text;
  2. a word of the name starts with it;
  3. the name contains it;
  4. the letters come in order, with gaps, such as "grdn" for "Garden";
  5. one letter is wrong, missing or extra, for a typed text of 4 letters or more.

  Tags that match equally well keep the order of use. A typed text that matches no rule shows no tag.
- **What a line shows:** the colour of the tag as its dot, and the name with the matched letters in bold.
- **A new tag:** when no tag has exactly the typed name, the last line is "Make the tag “…”". Enter on it, or Enter with no line chosen, makes the tag, as Enter does today. When a tag has the same name, in another case too, Enter adds that tag, as today.
- **Keyboard:** Down and Up move through the lines, and Enter takes the chosen one. Escape closes the list, and a second Escape clears the field. Tab leaves the field without a change. Home and End stay in the text. After a tag is added, the field is empty, and the list stays open for the next tag.
- **Pointer:** a click on a line takes it. A click outside closes the list.
- **Texts:** the words come from `texts()` in English and Danish, such as "Make the tag “{name}”" and "Lav etiketten “{name}”". A screen reader hears the number of matches, through a live region, such as "3 tags match".
- **Where:** the same component serves each place with "Add a tag": the page of a home, and the rows and cards of the list if they have the field.

## Acceptance criteria

- [x] While the user types, a list shows the tags that the home does not have, filtered and ranked by the matching rules above
- [x] The matching is fuzzy: it forgives case, accents and one wrong letter, keeps "æ", "ø" and "å", and has tests for each rule and its order
- [x] Each line shows the colour of its tag, and the matched letters in bold
- [x] "Make the tag “…”" is the last line when no tag has exactly that name
- [x] The field follows the WAI-ARIA combobox pattern. A screen reader hears the chosen line and the number of matches
- [x] Down, Up, Enter, Escape and Tab work as above, and the whole flow works by keyboard only
- [x] The `<datalist>` is gone
- [x] The texts are in English and Danish
- [x] Tests use invented tags

## What differs from the plan

The work began from a short brief; this full plan reached the base while it ran, and the build was then brought to it. What still differs:

- **Rule 5 matches the start of the name**, not only the whole name: "gsrde" finds "Garden" while the name is still being typed. The plan names the change but not what it stands against, and the start serves the field better.
- **The favourite tag is never in the list.** The plan says "all tags that the home does not have yet"; the star is the control for the favourite, so the field leaves it out.
- **The eight visible lines are a fixed height in CSS** (`max-height` for about eight lines at the type size of the list). jsdom cannot test layout, so no test pins it; the chosen line scrolls into view.
- **The page of a home is today the only place with the field.** No row or card has one, so no other place serves the component yet.
