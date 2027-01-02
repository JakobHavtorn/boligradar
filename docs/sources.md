# Sources

Boligradar collects the homes for sale from the sites of the estate agents, slowly and politely, and combines the same home from many of them.

## Indexes

Make a search and add a region. Boligradar then collects its homes from danbolig and home, and shows them as they arrive. It collects again when you press "Collect now". While it runs, it also collects by itself each region whose last run is more than 6 hours old. It checks at start, when you open the page or come back to its tab, and about every 15 minutes. A source that failed waits for "Collect now".

Both indexes show homes from many agents. Boligradar combines them, and shows how many homes each one has. When it combines two homes by mistake, press "Not the same home" on the page of the home. A short status line over the results tells what a run is doing; the details stay one hover or click away.

When an index still lists a home, but the site of its seller has no page for it in two complete runs in a row, the home gets the mark "Perhaps no longer for sale". Each search chooses what to do with such homes: show them with the mark, show them, or hide them.

## The seller's own site

For a home that one of these agents sells, Boligradar also reads the page on the agent's own site: home, Nybolig, Estate, EDC, LokalBolig, Lokalt Liebhaveri, &Living, Lilienhoff, Bjørn & Byskov, Gravelstone, Nonbo & Eland, RealMæglerne and Byens Bolig. When an index does not tell who sells a home, Boligradar looks for its address on the sites of the agents that list their homes with one.

The page of a home opens the page of its agent, or an email in Danish in your own mail program with your questions; Boligradar sends nothing. The email names the local shop that handles the sale, never the head office of a chain.

## Switches

Each source has a switch. New settings files show all switches. EDC is off until you switch it on, and all others are on. To an older file you can add a switch, with the name of the source. Put a name with a space or a sign in quotes, such as `[sources."&Living"]`. For example:

```toml
[sources.EDC]
enabled = true
```

EDC's [terms](https://www.edc.dk/om-edc/politikker/ansvarsfraskrivelse/) allow downloads for personal, non-commercial use. They prohibit text and data mining and automated analysis, and require a written agreement for use of the data by others. So decide for yourself whether to switch it on.

## From the command line

`uv run boligradar collect --postcode 8000` does the same without the page. Add `--type apartment` for apartments, and `--help` lists the other types. `--municipality` names a whole municipality.
