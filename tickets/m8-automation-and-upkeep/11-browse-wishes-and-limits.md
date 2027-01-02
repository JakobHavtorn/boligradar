# 11: Browse the wishes and limits before adding one

**What to build:** "Add a wish" and "Add a limit" let the user see what each field means before adding it. The control stays small on the page.

**Blocked by:** m8-17, m8-18

**Status:** done

Today both are a plain `<select>` (`web/src/editor/AddMenu.tsx`) with the label of each field, in groups. The label alone does not say what a field measures, where its value comes from, or how often it is known. `Field` in `web/src/api.ts` has no text that explains the field.

Decided with the user on 2 January 2027, so no prototype round:

- **The control is a small searchable list** that opens from the button, with one line of help under each name and the full help on hover or focus. It stays the size of a menu.
- **The help of a field says** what it measures, its unit, its source (a register, the listing, the model, or a calculation), whether it is an estimate, and the fields it needs (`needs`).
- **Each field shows how many homes of the search have a known value, as `N/total`.** The user prefers `N/total` over a percentage. The total counts the homes that the field applies to.
- **Why the blockers:** the control replaces `AddMenu.tsx`, whose texts m8-17 moves to `texts()`, and the help goes out as a key with values, the seam of m8-18.

Then:

- [x] Each field has a short help text on the server, sent with `Field`. A test fails when a field has none
- [x] "Add a wish" and "Add a limit" use the same control
- [x] The user can search the fields by name and by words of the help
- [x] Each field shows how many homes of the search have a known value, as `N/total`
- [x] The help of the highlighted field shows without a click, by mouse and by keyboard
- [x] Groups stay, and a field that is already added is not offered
- [x] The control works by keyboard and with a screen reader: arrows move, Enter adds, Escape closes
- [x] Closed, the control takes no more room than the menu of today, also on a narrow window
- [x] The browser tests add a wish and a limit through the new control
