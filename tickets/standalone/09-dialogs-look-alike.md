# 09: The dialogs of the sidebar look alike, and the daily cap gets a field

**What to build:** The dialogs "Model", "Aktivitet" and "Rapporter" get the look of "Data" and "Nøgler": the same headings, rows, spacing, button placement and section grouping. The dialog "Model" gets a field for how many homes the model may read each day.

**Blocked by:** None

**Status:** done

## Why

The dialogs of the sidebar grew one by one and differ in structure and spacing. The user wants them to look alike, with "Data" and "Nøgler" as the pattern. The daily cap of the readings stands in settings.toml only; the dialog shows the count but cannot change it.

## Acceptance criteria

- [x] Model, Aktivitet and Rapporter use the structure of Data and Nøgler: headings, rows, spacing, the close button in the same place
- [x] The dialog Model has a number field for how many homes the model may read each day; it shows the setting `readings_per_day` until the user chooses a number, it stores that choice, and the page says the new cap at once
- [x] Every new word comes from texts(), in English and Danish
- [x] Everything works by keyboard
- [x] The tests and browser tests of the three dialogs pass, and cover the new field

## Notes

- **The choice lives in the database, not in the settings file.** The first text of the second criterion said that the field reads and writes `readings_per_day` in the settings. The program writes `settings.toml` once, when the file is not there, and never again: the file is the user's. So the field stores the choice in the table `readings_per_day`, and that choice counts in place of the setting. The account of the model follows the same pattern in m8-06.
- **What covers the new field:** `web/src/ModelDialog.test.tsx` changes the number by keyboard and sees the new cap at once. `tests/app/test_auto_reader.py` covers the choice on the server and its bounds, 0 to 2,000. No browser test opens the field; the browser tests open the window "Model" in m5 and walk the pages in Danish.
- **Checked by keyboard in Chrome:** the five windows open with Enter, have one Close button as their last button, close with Escape, and give the focus back to their button in the sidebar. Tab reaches Close in the window "Model".
- **Open:** when the user presses Enter and an arrow key at once, the arrow key steps from the old number. The field shows the old number until the server answers. The gap is short, and the result is a valid number.
