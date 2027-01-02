# The model

A language model can read what no field and no register states. It is off until you switch it on, and everything else works without it.

The model never supplies a price, an area, a build year, a distance, a travel time or a cost: those come from data or code. It reads the listing text, the photos and the documents, and Boligradar checks each quote and each number of what it says against the text it rests on.

## The account

Switch the model on under "Model" on the page. That page names the provider, the account and the data that goes there. The page lists the accounts that it finds on this computer, so you can change to another one there. With another account, the model is off until you allow that one too.

It needs [Claude Code](https://code.claude.com) or [opencode](https://opencode.ai), signed in. `settings.toml` names the program and the models. opencode can also use a model that runs on your own computer. Boligradar finds each folder such as `~/.claude-personal`, which you made with `CLAUDE_CONFIG_DIR=~/.claude-personal claude`, and each provider of opencode. `settings.toml` names the account and the models until you choose there.

## What it reads

While the model is on, it reads the homes of your searches by itself, in one reading per home: the texts of all the listings and up to 40 photos together, with the findings of its documents as evidence. The best scores of all searches come first. It stops after 50 homes a day, and then a button lets it read 50 more. Under "Model", the field "Homes a day" changes that number, and the page uses the new number at once. `readings_per_day` in `settings.toml` sets the number until you change the field. Each search has a switch, under "Reading" in its editor.

It reads several homes at the same time: while the model reads one, the photos of another download. Each source still sees one home at a time, one request after the other, with the pause. `readings_at_once` in `settings.toml` says how many (3 at first), and the page under "Model" can change it.

Each fact of the reading names its evidence: a quote of a text, a photo, or a finding of a report. When the sources disagree, the fact shows the conflict, with the evidence on each side, and no value. A changed text, new photos or a new report make the reading old, so the home is read again.

The documents of a home, the reports that you add and the fetched local plans, are a reading of their own: see [compare and documents](compare-and-documents.md) and [registers](registers.md).

## Ask a question

Press "Ask" at the bottom of the page, or the key `a`. The box asks about the home on the page, or about all homes of the search. It looks up what the page shows, so the answer matches the page. A switch leaves out your budget, places, wishes, notes and ratings.

## How often is it right?

Open a home that the model has read, and press "Label this home". You say what the text and the photos state, before you see what the model says. Then count, also for two models:

```bash
uv run boligradar measure --model claude-haiku-5-5 --model claude-sonnet-5-5
```

With 10 homes that state a fact, the page shows the count beside each limit on it.

A seller can write orders to a model in a listing. This command sends 12 invented texts with such orders, and says which ones have an effect:

```bash
uv run boligradar orders --model claude-haiku-5-5
```
