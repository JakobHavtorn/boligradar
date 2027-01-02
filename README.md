<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/banner-dark.svg">
    <img src="docs/assets/banner-light.svg" alt="Boligradar: finds and compares homes for sale in Denmark, for your household, on your own computer." width="640">
  </picture>
</p>

[![CI](https://github.com/JakobHavtorn/boligradar/actions/workflows/ci.yml/badge.svg)](https://github.com/JakobHavtorn/boligradar/actions/workflows/ci.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-0b5570)](LICENSE)
![Python](https://img.shields.io/badge/python-3.12%2B-0b5570)
![Node](https://img.shields.io/badge/node-24%2B-0b5570)

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/app-dark.png">
    <img src="docs/assets/app-light.png" alt="A search of Boligradar: the sidebar, the ranked homes beside the map, and the page of a home." width="960">
  </picture>
</p>

## What it does

- Collects the homes for sale from the sites of the estate agents, and combines the same home from many of them — [sources](docs/sources.md)
- Scores each home against your limits, wishes and budget, and estimates the monthly cost of each home type — [home types and costs](docs/home-types-and-costs.md)
- Reads the public registers for buildings, land, earlier sales, plans and risks — [registers](docs/registers.md)
- Calculates travel times on your own computer, with a map that works offline — [map and travel](docs/map-and-travel.md)
- Reads listings, photos and reports with a language model, and checks every quote — [the model](docs/model.md)
- Compares homes and groups side by side — [compare and documents](docs/compare-and-documents.md)
- Keeps your searches, budget and listings on your computer, with backups — [backups](docs/backups.md)

All pages: [docs](docs/README.md).

## Getting started

You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer. Boligradar works on Linux, and on macOS 15 or later with an Apple processor.

```bash
npm --prefix web ci && npm --prefix web run build
uv run boligradar serve --demo               # look around with invented homes: http://localhost:8765
uv run boligradar serve                      # the real thing
```

Your data lives in a folder outside this repository, and the page listens on localhost only. To start with your computer and open the page as an app: [install](docs/install.md).

## Privacy and the sources

Searches, budgets, notes, documents and the collected listings stay on your computer. Questions that you ask [the model](docs/model.md) go to its provider, and only when you switch it on. The [public registers](docs/registers.md) get the postcodes and shapes of your searches — never your budget. Each source has a switch and terms to respect: [sources](docs/sources.md).

## Status

Milestones 1 to 6 are built, except for some points about schools and earlier sales. Milestone 8 is in progress, and email alerts come after it. See [all milestones](SPEC.md#milestones).

## Contributing

Work comes as tickets under [tickets/](tickets/), and coding agents follow [AGENTS.md](AGENTS.md). Read [SPEC.md](SPEC.md) first: it holds the terms, the principles and the design. Check a change with:

```bash
uv run ruff format --check && uv run ruff check && uv run mypy && uv run lint-imports && uv run pytest
npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test
npm --prefix web run build && npm --prefix web run e2e    # e2e needs Chrome
```

## Licence

[MIT](LICENSE)
