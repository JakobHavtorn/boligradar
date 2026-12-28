# Boligradar

Finds and compares homes for sale in Denmark. It runs on your own computer, and your searches, budget and collected listings stay there.

Status: milestone 1 is in progress.

## Start

You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer.

```bash
npm --prefix web ci && npm --prefix web run build
uv run boligradar serve                      # then open http://localhost:8765
```

Make a search and add a region. Boligradar then collects its homes from danbolig and home, slowly, and shows them as they arrive. It collects again when you press "Collect now", and at start when the data is more than a day old.

Both show homes from many agents. Boligradar combines them, and shows how many homes each one has. When it combines two homes by mistake, press "Not the same home" on the page of the home.

For a home that one of these agents sells, it also reads the page on the agent's own site: home, Nybolig, Estate, EDC, LokalBolig, Lokalt Liebhaveri, &Living, Lilienhoff, Bjørn & Byskov, Gravelstone, Nonbo & Eland, RealMæglerne and Byens Bolig. When an index does not tell who sells a home, Boligradar looks for its address on the sites of the agents that list their homes with one. Each source has a switch. New settings files show all switches. EDC is off until you switch it on, and all others are on. To an older file you can add a switch, with the name of the source. Put a name with a space or a sign in quotes, such as `[sources."&Living"]`. For example:

```toml
[sources.EDC]
enabled = true
```

EDC's [terms](https://www.edc.dk/om-edc/politikker/ansvarsfraskrivelse/) allow downloads for personal, non-commercial use. They prohibit text and data mining and automated analysis, and require a written agreement for use of the data by others. So decide for yourself whether to switch it on.

A search has houses and terraced houses until you choose other types. Press "Apartment" in the search to add apartments. Boligradar then collects them too. It does not know the loan of an association (fælleslån), so ask the agent.

`uv run boligradar collect --postcode 8000` does the same without the page. Add `--type apartment` for apartments. `uv run boligradar --data <folder> serve --demo` uses invented homes and sends no request to a real source.

Your data lives in a folder outside this repository. `serve` prints where. Set `BOLIGRADAR_DATA` or `--data` to move it.

## Addresses

Boligradar finds each home in the official address register, to know where it is. This needs a free key. Without one, everything else works.

1. Create an account and an API key on [Dataforsyningen](https://docs.dataforsyningen.dk/brugerstyring/brugerkonto).
2. Save the key as the only text in a file with the name `dataforsyningen-key`, in the data folder that `serve` prints. Never save it in this repository.
3. Press "Collect now", or restart.

A key on a personal account lasts at most 14 days. You can renew it there, and the key stays the same. A key from an organisation can last 2 years. When the key no longer works, the page says so, with a link to the page that renews it. Press "Check again" afterwards.

The same key gives the borders of your regions for the map. It also tells which postcodes a region touches that you draw on the map. The service gets the addresses of the homes, the postcodes and municipalities of your searches, and the shapes that you draw. It gets no budget, limit or score.

## Plans and risks

After each collection, Boligradar asks open services of the authorities about the place of each home that a search wants. It sends the coordinates of the home and the code of its municipality. This needs no key of its own, but it needs the address of the home, so see "Addresses".

The page of a home shows its local plans, proposals nearby, its preservation value, and whether rain or the sea can be a problem. A home can also have a warning in the list. "Not checked" never means "no risk".

## Map

The map of Denmark is one file of about 625 MB on your own computer. Press "Download the map" on the page, or run:

```bash
uv run boligradar map download
```

The page gets the streets from that file, so the map works offline and does not depend on a map service. The file comes from [Protomaps](https://protomaps.com), with data from OpenStreetMap. Download it again when you want newer streets.

Without the file, the homes and the regions still show, on an empty background.

To draw a region, press "Draw a region" or the key `d`. Then draw around the area with the mouse or a finger. Homes inside the line count.

## Backups

Boligradar keeps copies of your searches, ratings, notes, documents, settings and old prices. It makes one each day that you use it and something has changed, and one before a new version changes the database. They lie in the folder `backups` in your data folder. It keeps the last 14 days with a copy, and the last 5 copies from before a change. The top of the page says when the last one was made.

To make one now, or to go back to one, stop `serve` first for `restore`:

```bash
uv run boligradar backup
uv run boligradar restore                    # shows the list, and asks which one
```

What you had before you went back is kept too, so you can undo it in the same way.

A copy on the same disk does not help when the disk breaks. So name a second folder in `settings.toml`, such as one that iCloud keeps. The copies there have your budgets, notes and documents in them.

```toml
[backup]
second_folder = "~/Library/Mobile Documents/com~apple~CloudDocs"
```

On a new computer, `uv run boligradar restore --from <that folder>` brings your data back. Keys, the map and the roads are in no backup, so add them again.

## Compare

Press "Compare" or the key `s` to see groups of homes side by side: regions, or groups by any field, such as build year. To see single homes side by side, pick 2 to 4 of them with the box on each home or the key `x`, and press `v`.

The page also says how the price per m² of a home lies beside similar homes nearby, and beside its postcode. These are asking prices of homes for sale now, not what homes were sold for.

## Documents

- [Specification](SPEC.md)
- [Milestone 1](tickets/m1-walking-skeleton/PRD.md)
- [Milestone 2](tickets/m2-map-and-more-sources/PRD.md)
- [Milestone 3](tickets/m3-public-registers/PRD.md)
- [Guide for coding agents](AGENTS.md)

Licence: [MIT](LICENSE).
