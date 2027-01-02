# 09: The dialogs of the sidebar look alike, and the daily cap gets a field

**What to build:** The dialogs "Model", "Aktivitet" and "Rapporter" get the look of "Data" and "Nøgler": the same headings, rows, spacing, button placement and section grouping. The dialog "Model" gets a field for how many homes the model may read each day.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The dialogs of the sidebar grew one by one and differ in structure and spacing. The user wants them to look alike, with "Data" and "Nøgler" as the pattern. The daily cap of the readings stands in settings.toml only; the dialog shows the count but cannot change it.

## Acceptance criteria

- [ ] Model, Aktivitet and Rapporter use the structure of Data and Nøgler: headings, rows, spacing, the close button in the same place
- [ ] The dialog Model has a number field for how many homes the model may read each day; it reads and writes `readings_per_day` in the settings, and the page says the new cap at once
- [ ] Every new word comes from texts(), in English and Danish
- [ ] Everything works by keyboard
- [ ] The tests and browser tests of the three dialogs pass, and cover the new field
