# Boligradar

Finds and compares homes for sale in Denmark. It runs on your own computer, and your searches, budget and collected listings stay there.

Status: milestones 1 to 6 are built, except for some points about schools and earlier sales. Milestone 8 is in progress: next come the rest of the page in Danish and easier choices of wishes and limits. Email alerts (milestone 7) come after that. The [specification](SPEC.md#milestones) has all milestones.

## Start

You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer. Boligradar works on Linux, and on macOS 15 or later with an Apple processor. The route planner is a ready program only for those.

```bash
npm --prefix web ci && npm --prefix web run build
uv run boligradar serve                      # then open http://localhost:8765
```

### Open it like an app

After the first start, you need no terminal:

```bash
uv run boligradar autostart on               # starts Boligradar each time you sign in
uv run boligradar autostart status           # whether it is on, and the end of its log
uv run boligradar autostart off              # removes all that `on` made
```

Run `on` from a terminal in which `claude` or `opencode` works. The system gives a program that it starts a short `PATH`, so `on` stores the `PATH` of that terminal. It says which program it does not find. On macOS it makes a LaunchAgent, and on Linux a systemd service, both for you only. It uses the same data folder as `serve`, and listens on this computer only. After a crash, the system starts it again, but after 5 starts in 10 minutes it stops. The log is `logs/boligradar.log` in the data folder, and it is at most 2 MB.

Then install the page as an app:

- **Chrome:** open http://localhost:8765, and choose "Install Boligradar" in the address bar or in the menu.
- **Safari:** open http://localhost:8765, and choose File > Add to Dock.

The app has its own window and icon, and "← Back" at the top. Links to agents and registers open in the browser. When Boligradar does not run, the window says so, and how to start it.

Make a search and add a region. Boligradar then collects its homes from danbolig and home, slowly, and shows them as they arrive. It collects again when you press "Collect now". While it runs, it also collects by itself each region whose last run is more than 6 hours old. It checks at start, when you open the page or come back to its tab, and about every 15 minutes. A source that failed waits for "Collect now".

Both show homes from many agents. Boligradar combines them, and shows how many homes each one has. When it combines two homes by mistake, press "Not the same home" on the page of the home.

For a home that one of these agents sells, it also reads the page on the agent's own site: home, Nybolig, Estate, EDC, LokalBolig, Lokalt Liebhaveri, &Living, Lilienhoff, Bjørn & Byskov, Gravelstone, Nonbo & Eland, RealMæglerne and Byens Bolig. When an index does not tell who sells a home, Boligradar looks for its address on the sites of the agents that list their homes with one. Each source has a switch. New settings files show all switches. EDC is off until you switch it on, and all others are on. To an older file you can add a switch, with the name of the source. Put a name with a space or a sign in quotes, such as `[sources."&Living"]`. For example:

```toml
[sources.EDC]
enabled = true
```

EDC's [terms](https://www.edc.dk/om-edc/politikker/ansvarsfraskrivelse/) allow downloads for personal, non-commercial use. They prohibit text and data mining and automated analysis, and require a written agreement for use of the data by others. So decide for yourself whether to switch it on.

A search has houses and terraced houses until you choose other types: apartments, holiday homes, cooperative homes (andelsboliger) or plots. Boligradar then collects them too. Each type has its own loan and costs:

- **Apartment:** we do not know the loan of the association (fælleslån), so ask the agent.
- **Holiday home:** a mortgage covers at most 75%. We cannot estimate the heating, so the monthly cost says "at least" until you untick "Count heating".
- **Cooperative home:** the whole loan is a bank loan. The price per m² uses the technical price, which includes your part of the debt of the association.
- **Plot:** a mortgage covers at most 40%. The monthly cost says "at least", because it has no house.

`uv run boligradar collect --postcode 8000` does the same without the page. Add `--type apartment` for apartments, and `--help` lists the other types. `uv run boligradar --data <folder> serve --demo` uses invented homes and sends no request to a real source.

Your data lives in a folder outside this repository. `serve` prints where. Set `BOLIGRADAR_DATA` or `--data` to move it.

## The key for public registers

Boligradar finds each home in the official address register, to know where it is. This needs a free key for [Datafordeler](https://datafordeler.dk), where the state gives out its registers. Without a key, everything else works.

1. Create a user on [portal.datafordeler.dk](https://portal.datafordeler.dk/hjem). An e-mail address is enough. The [official guide](https://datafordeler.dk/media/jajckqtc/guide-til-brugeroprettelse-paa-datafordeler-administration.pdf) shows each step.
2. Create an IT-system there, and an API key for it. Copy the key at once, because the site shows it only one time.
3. Press "Keys" at the top of the page, and add the key there. Name the day when you made it.
4. A new key works after about 15 minutes. Then press "Test".

A key lasts 2 years. The page warns 30 days before it ends, and when it no longer works. When you replace a key, the old one stays in use until the new one works. "Test" also tells whether the key or the service is the problem.

Each key lies in a file of its own in the data folder, which only you can read. The page shows only its last characters. A file `datafordeler-key` that you made by hand works as before.

The same key gives the borders of your regions for the map. It also tells which postcodes a region touches that you draw on the map. Datafordeler gets the postcodes and municipalities of your searches, the roads where the homes are, and the shapes that you draw. It gets no budget, limit or score.

## Heating cost

The monthly cost has heating and hot water in it. Boligradar takes the kind of heating from the building register, the living area, and what homes with the same energy label really use. Without a label it uses the build year, and the page says so. The prices are averages of the country, and `settings.toml` has them with their sources. Enter the price of your own district heating company there for a better estimate.

A search can leave out heating: untick "Count heating" in its budget. A search from before heating existed starts without it, so that its budget still means the same.

## Buildings and land

The same key gives the property number and the land of each home from the cadastre, and its buildings from the building register (BBR). Boligradar uses a fact from there when the listing does not state it, and the page says so. When the two differ, the listing counts, and the page shows both. Owners report the facts in BBR, so they can be old or wrong.

## Public valuation and owner cost

The page of a home shows its public valuation. When no listing states the owner cost (ejerudgift) of a house, Boligradar estimates it from the taxes, the insurance and other fixed costs. The page and the lists mark it as an estimate. When a listing states an owner cost that is far from the estimate, the page says so. An apartment gets no estimate, because the fee of its association is unknown.

## Earlier sales

OIS shows the earlier sales of a home, and allows only lookups by hand. So the page of a home copies the property number and opens OIS. You copy the page with the sales and paste it, and Boligradar reads the sales from the text. You can also type a sale. The page then compares the asking price with the last normal sale, and with how prices in that part of the country rose. The sales stay on your computer.

## Plans and risks

After each collection, Boligradar asks open services of the authorities about the place of each home that a search wants. It sends the coordinates of the home and the code of its municipality. This needs no key of its own, but it needs the address of the home, so see "The key for public registers".

The page of a home shows its local plans, proposals nearby, its preservation value, whether rain or the sea can be a problem, and whether a region has registered contaminated soil on the plot or near it. It also shows the noise from roads, railways and Copenhagen Airport. A search can have a limit or a wish for road noise, for a lake or a stream on the plot or within 100 m, for how much of the plot is protected nature, and for protected nature within 100 m. The lakes and streams come from the detailed public map, protected or not, but small garden ponds are often missing. A model that reads the text and the photos can add those, and the page says so. So a wish hides less than a limit. Outside the largest towns the noise map has only the large roads, so there the road noise is often unknown. A home can also have a warning in the list. "Not checked" never means "no risk".

## Map

The map of Denmark is one file of about 625 MB on your own computer. Press "Download the map" on the page, or run:

```bash
uv run boligradar download map
```

The page gets the streets from that file, so the map works offline and does not depend on a map service. The file comes from [Protomaps](https://protomaps.com), with data from OpenStreetMap. Download it again when you want newer streets.

Without the file, the homes and the regions still show, on an empty background.

To draw a region, press "Draw a region" or the key `d`. Then draw around the area with the mouse or a finger. Homes inside the line count.

## Travel times

Travel times are calculated on your own computer too. Press "Download the road network" in a search, or run:

```bash
uv run boligradar download roads
```

This gets the roads of Denmark, about 500 MB, and builds a network in less than a minute. The network keeps the file of the roads, so it uses about 1.1 GB. The roads come from [Geofabrik](https://download.geofabrik.de), with data from OpenStreetMap. No place of yours leaves the computer.

Trips by public transport need the timetables too. Press "Data" in the sidebar, then "Download the timetables", or run:

```bash
uv run boligradar download timetables
```

This gets the timetables of all of Denmark from [Rejseplanen](https://www.rejseplanen.dk), about 50 MB and with no key, and builds the network again with them. That takes about 15 minutes and up to 4 GB of memory, and the network then uses about 1.25 GB. The timetables cover about three months, and have no delays. Download newer ones now and then: the page shows the day of the last download.

## Model

A language model can read what no field and no register says. It is off until you switch it on, under "Model" on the page. That page names the provider, the account and the data that goes there. The page lists the accounts that it finds on this computer, so you can change to another one there. With another account, the model is off until you allow that one too.

While the model is on, it reads the homes of your searches by itself: the listing text, and some photos for what no text states. The best scores of all searches come first. It stops after 50 homes a day, and then a button lets it read 50 more. `readings_per_day` in `settings.toml` changes that number, and each search has a switch.

You can also ask it a question, such as "what if we put in 200,000 kr. more?". Press "Ask" at the bottom of the page, or the key `a`. The box asks about the home on the page, or about all homes of the search. It looks up what the page shows, and Boligradar checks each quote and each number of its answer. A switch leaves out your budget, places, wishes, notes and ratings.

You can add papers of a home as PDF files: the condition report, the electrical report, the local plan, the energy label report, and the papers of the association or the sale. The model finds the remarks and the rules that matter, each with its page. The files stay on your computer, and while the model is on, it reads the text of each one by itself. A report can name people, so switch the model off before you add one that it must not get. Pictures of pages go only when you allow them, and a grade that is only a drawn sign needs them.

How often is it right? Open a home that the model has read, and press "Label this home". You say what the text and the photos state, before you see what the model says. Then count, also for two models:

```bash
uv run boligradar measure --model claude-haiku-5-5 --model claude-sonnet-5-5
```

With 10 homes that state a fact, the page shows the count beside each limit on it.

A seller can write orders to a model in a listing. This command sends 12 invented texts with such orders, and says which ones have an effect:

```bash
uv run boligradar orders --model claude-haiku-5-5
```

It needs [Claude Code](https://code.claude.com) or [opencode](https://opencode.ai), signed in. `settings.toml` names the program and the models. opencode can also use a model that runs on your own computer. When you have several accounts, choose one under "Model". Boligradar finds each folder such as `~/.claude-personal`, which you made with `CLAUDE_CONFIG_DIR=~/.claude-personal claude`, and each provider of opencode. `settings.toml` names the account and the models until you choose there. Everything else works without a model.

## Local plans

A local plan has rules about roofs, fences, carports and all-year living that stand only in its document. You can add the file to a home by hand, under "Documents". Boligradar can also fetch it for you.

This is off, because the site with the documents, `dokument.plandata.dk`, refuses programs in its `robots.txt`. Switch it on only when the authority behind Plandata.dk allows it for you. Set this in `settings.toml`, and restart. A new file already has the section, with `enabled = false`: change it there. An older file does not have it: add it.

```toml
[sources."dokument.plandata.dk"]
enabled = true
```

Boligradar then gets the plans of the homes that fit the limits of your searches. It gets one at a time, with 10 to 13 seconds between two, and each plan only once. The line about the collection shows how many are left, and has a button to stop. While the model is on, it reads each plan by itself. `plans_per_day` in `settings.toml` limits that for the fetched ones.

## Backups

Boligradar keeps copies of your searches, assessments, notes, documents, settings and old prices. It makes one each day that you use it and something has changed, and one before a new version changes the database. They lie in the folder `backups` in your data folder. It keeps the last 14 days with a copy, and the last 5 copies from before a change. The top of the page says when the last one was made.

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

On a new computer, `uv run boligradar restore --from <that folder>` brings your data back. Keys, the map and the roads are in no backup, so add them again. The folder `local-plans` is in no backup either. The documents of your homes are in the backup, and Boligradar gets the others again when it needs them.

## Compare

Press "Compare" or the key `s` to see groups of homes side by side: regions, or groups by any field, such as build year. To see single homes side by side, pick 2 to 4 of them with the box on each home or the key `x`, and press `v`.

The page also says how the price per m² of a home lies beside similar homes nearby, and beside its postcode. These are asking prices of homes for sale now, not what homes were sold for.

## Documents

- [Specification](SPEC.md)
- [Tickets](tickets/), with a plan for each milestone
- [Guide for coding agents](AGENTS.md)

Licence: [MIT](LICENSE).
