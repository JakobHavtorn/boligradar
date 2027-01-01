# 03: A README that sells the tool, docs for the details, and a logo

**What to build:** A short README that shows what Boligradar does and gets a new user to a running page in a few minutes. The details of each feature move to `docs/`. A logo and a banner, drawn from the icon of the app, give the README and the tool one face.

**Blocked by:** None

**Status:** ready-for-agent

## Why

The README has 203 lines. It starts well, but after "Start" it turns into a manual: autostart, sources and their terms, home types, the key for public registers, heating, valuations, sales, plans, map, travel times, the model, local plans, backups, compare and documents. A visitor on GitHub sees no picture of the tool and no short path to try it. A good open-source README answers three questions at a glance: what it is, what it looks like, and how to start.

## What we have

- `web/public/icon.svg`, drawn by `web/icons.py` from one set of shapes: a white house under two radar rings, with a signal dot, on deep blue. Colours: `DEEP #0b5570`, `SEA #bfe3ee`, `WHITE #ffffff`, `SIGNAL #c40d6b`.
- `docs/adr/` holds the decisions. No other docs yet.
- Three places point to the README and must follow the move: `pyproject.toml` (`readme`), the settings template (`settings.py`: backups, "See README.md"), and the page (`LocalPlans.tsx`: "README.md tells how").
- `serve --demo` shows invented homes. Screenshots must come from there only: this is a public repository.

## The README

In this order, about 80 lines at most:

1. **Banner:** the logo, the name, and one line: what it does, for whom, and that it runs on your own computer.
2. **Badges:** CI, licence, Python and Node versions. No more.
3. **A picture of the tool:** one screenshot or a short GIF of a search with its homes on the map and the page of a home. Light and dark, with `<picture>` and `prefers-color-scheme`.
4. **What it does:** five to seven points, each one line with a link to its page in `docs/`. For example: collects from the agents and combines them, scores homes against your wishes, estimates loan and monthly cost, reads registers for risks, travel times, a model that reads the listing and the reports, your data stays local.
5. **Getting started:** what you need, then the shortest path: `uv sync`, build the page, `serve --demo` to look around, then `serve` for real. Under ten commands.
6. **Privacy and the sources:** three or four lines. What stays on the computer, what goes to a model, and that each source has a switch and terms to respect. Link to `docs/sources.md`.
7. **Status:** one line and a link to the milestones in the spec.
8. **Contributing:** a link to `AGENTS.md` and `SPEC.md`, and how to run the checks.
9. **Licence.**

## docs/

Move the rest of the README, not rewrite it, into pages of one topic each. A proposal:

| Page | From the README |
|---|---|
| `docs/install.md` | "Start", "Open it like an app" (autostart, install as an app), the data folder |
| `docs/sources.md` | The sources, their switches, the terms of EDC, how homes are combined |
| `docs/home-types-and-costs.md` | Home types, heating cost, public valuation and owner cost, loans |
| `docs/registers.md` | The key for public registers, buildings and land, earlier sales, plans and risks, local plans |
| `docs/map-and-travel.md` | Map, travel times |
| `docs/model.md` | The model, what it reads and what it never supplies |
| `docs/backups.md` | Backups |
| `docs/compare-and-documents.md` | Compare, documents |
| `docs/README.md` | An index of the pages above |

Each page starts with one sentence on what the feature does, then the how. Keep the style of the spec: Simplified Technical English.

## Logo and banner

- The logo is the icon of the app, as it is. Do not draw a second mark. Add a wordmark "Boligradar" beside it.
- Draw the logo and the banner from the same shapes as the icon: extend `web/icons.py`, or give it a shared module, so that a change of colour reaches all of them.
- Files: `docs/assets/logo.svg`, and `docs/assets/banner-light.svg` and `banner-dark.svg` of about 1280 × 320. Also a social preview of 1280 × 640 PNG for the settings of the GitHub repository (uploaded by hand).
- The page of the tool shows the same logo in its header, in place of plain text, if it fits the "Design rules" of the spec. Check it by keyboard and with a screen reader label.

## Acceptance criteria

- [ ] The README follows the order above, in about 80 lines or fewer, with the banner, a picture of the tool and a getting started of at most ten commands
- [ ] Each part of the old README is on a page in `docs/`, linked from the README and from `docs/README.md`. No fact is lost
- [ ] `pyproject.toml`, the settings template and `LocalPlans.tsx` point to the new pages
- [ ] Logo, banners and social preview come from the shapes of `web/icons.py`, in light and dark
- [ ] All screenshots show invented homes from `serve --demo`. No real address, listing or search
- [ ] Each link in the README and in `docs/` works. Check them with a link checker in CI, or once by hand
- [ ] The README reads well on GitHub in light and dark mode
