# AGENTS.md

Guide for coding agents that work on Boligradar. Read [SPEC.md](SPEC.md) first: it holds the terms, the principles and the design.

## Rules that are easy to break

- **Public repository:** never commit real listings, saved real pages, searches, budgets, addresses or keys. Tests use invented data. Real data lives in the data folder outside the repository.
- **Collecting:** follow "Rules for collecting" in the spec. Tests never call a real source. The one exception is under "Commands", and it never runs by itself.
- **Unknown is not "no":** a missing value stays missing through every filter, score and page.
- **Model:** the model never supplies price, area, build year, distance, travel time or cost.
- **Modules:** a module never imports `app` or another module. Shared types live in `model`.
- **Page:** follow the "Design rules" in the spec. Test every page change by keyboard.
- **Money:** use `Decimal`, never `float`.
- **Comments on attributes:** explain a field, constant or enum member with `#`, on the same line or, when it does not fit, on the line above. Docstrings are for modules, classes and functions.

## Tickets

Tickets live in `tickets/<milestone>/<NN>-<slug>.md`, next to the milestone's `PRD.md`.

A ticket that belongs to no milestone lives in `tickets/standalone/<NN>-<slug>.md`. Its milestone in the branch name is `standalone`, as in `ticket/standalone-01`. Do not put a ticket in a milestone that does not fit it. When several standalone tickets share a goal, give them a milestone of their own.

A ticket is free when its status is `ready-for-agent`, every ticket in "Blocked by" is `done` on `main`, and no branch on the remote has its name. A ticket with the status `needs-detail` is not ready: its open questions come first.

1. **Find:** run `git fetch --prune`, read the tickets on `origin/main`, and list the claims with `git branch -r --list 'origin/ticket/*'`.
2. **Claim:** create a worktree with the branch `ticket/<milestone>-<NN>`, for example `ticket/m1-02`. Make an empty commit (`git commit --allow-empty -m "feat: claim m1-02"`) and push it. If the push is rejected, another agent has the ticket: take another one. The empty commit makes two claims differ, so the second push fails.
3. **Work:** meet the acceptance criteria. When the ticket is wrong, change it in the same PR and say why.
4. **Finish:** tick the criteria and set the status to `done` in the PR that completes the work. Open the PR to `main`.
5. **Release:** to give up a ticket, delete its remote branch.

Use exactly this branch name, because a claim needs a fixed name. Do not add an index of tickets: every PR would edit it.

## Commands

Set up once in each worktree. This needs [uv](https://docs.astral.sh/uv/) and Node 24 or newer:

```bash
uv sync
npm --prefix web ci
```

Run the tool with invented homes, in a data folder of its own:

```bash
npm --prefix web run build
uv run boligradar --data .data serve --demo   # http://localhost:8765
npm --prefix web run dev                      # optional: the page with live reload, next to `serve`
```

Check everything that CI checks:

```bash
uv run ruff format --check && uv run ruff check && uv run mypy && uv run lint-imports && uv run pytest
npm --prefix web run lint && npm --prefix web run typecheck && npm --prefix web test
npm --prefix web run build && npm --prefix web run e2e    # needs Chrome
```

Some tests call the real address service, for public buildings only. They run only when you name a file with a key:

```bash
BOLIGRADAR_LIVE_REGISTER_KEY_FILE=<file> uv run pytest tests/registers -k real_service
```

The open map services need no key. This test asks about public places:

```bash
BOLIGRADAR_LIVE_MAP_SERVICES=1 uv run pytest tests/registers -k real_services
```

Always pass `--demo` to `serve` during development. Without it, a search with a region sends requests to a real source.

After a change to what the API sends or gets, write the types of the page again. Never edit `web/src/server.ts` by hand:

```bash
npm --prefix web run types
```

To change the database, add the next numbered file in `src/boligradar/app/migrations/`. Never change a migration that is on `main`.
