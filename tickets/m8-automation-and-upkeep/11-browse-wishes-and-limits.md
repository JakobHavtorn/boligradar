# 11: Browse the wishes and limits before adding one

**What to build:** "Add a wish" and "Add a limit" let the user see what each field means before adding it. The control stays small on the page.

**Blocked by:** none

**Status:** needs-detail

Today both are a plain `<select>` (`web/src/editor/AddMenu.tsx`) with the label of each field, in groups. The label alone does not say what a field measures, where its value comes from, or how often it is known. `Field` in `web/src/api.ts` has no text that explains the field.

To decide first, with a prototype (`prototype` skill) of two or three ideas:

- What the control looks like. Ideas: a small searchable list that opens from the button, with one line of help under each name and the full help on hover or focus; a list on the left and a panel with the details of the highlighted field on the right; a dialog. Recommended: the first, because it stays the size of a menu.
- What the help of a field says. Proposed: what the field measures, its unit, its source (a register, the listing, the model, or a calculation), whether it is an estimate, and the fields it needs (`needs`).
- Whether it shows how many homes of the search have a known value. This helps the user see that "unknown" keeps a home in.

Then:

- [ ] Each field has a short help text on the server, sent with `Field`. A test fails when a field has none
- [ ] "Add a wish" and "Add a limit" use the same control
- [ ] The user can search the fields by name and by words of the help
- [ ] The help of the highlighted field shows without a click, by mouse and by keyboard
- [ ] Groups stay, and a field that is already added is not offered
- [ ] The control works by keyboard and with a screen reader: arrows move, Enter adds, Escape closes
- [ ] Closed, the control takes no more room than the menu of today, also on a narrow window
- [ ] The browser tests add a wish and a limit through the new control
