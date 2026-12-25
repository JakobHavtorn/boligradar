# AGENTS.md

Guide for coding agents that work on Boligradar. Read [SPEC.md](SPEC.md) first: it holds the terms, the principles and the design.

## Rules that are easy to break

- **Public repository:** never commit real listings, saved real pages, searches, budgets, addresses or keys. Tests use invented data. Real data lives in the data folder outside the repository.
- **Collecting:** follow "Rules for collecting" in the spec. Tests never call a real source.
- **Unknown is not "no":** a missing value stays missing through every filter, score and page.
- **Model:** the model never supplies price, area, build year, distance, travel time or cost.
- **Modules:** a module never imports `app` or another module. Shared types live in `model`.
- **Money:** use `Decimal`, never `float`.

## Tickets

Tickets live in `tickets/<milestone>/<NN>-<slug>.md`, next to the milestone's `PRD.md`. This replaces the `.scratch/` layout of the global rules.

A ticket is free when its status is `ready-for-agent`, every ticket in "Blocked by" is `done` on `main`, and no branch on the remote has its name.

1. **Find:** run `git fetch --prune`, read the tickets on `origin/main`, and list the claims with `git branch -r --list 'origin/ticket/*'`.
2. **Claim:** create a worktree with the branch `ticket/<milestone>-<NN>`, for example `ticket/m1-02`. Make an empty commit (`git commit --allow-empty -m "feat: claim m1-02"`) and push it. If the push is rejected, another agent has the ticket: take another one. The empty commit makes two claims differ, so the second push fails.
3. **Work:** meet the acceptance criteria. When the ticket is wrong, change it in the same PR and say why.
4. **Finish:** tick the criteria and set the status to `done` in the PR that completes the work. Open the PR to `main`.
5. **Release:** to give up a ticket, delete its remote branch.

These branch names replace the `agent/<date>-<slug>` form of the global rules, because a claim needs a fixed name. Do not add an index of tickets: every PR would edit it.

## Commands

Ticket `m1-01` adds the project setup and replaces this section. Until then, run the sample tests:

```bash
uv run --no-project --python 3.12 --with pydantic --with rapidfuzz --with pytest python -m pytest -q
```
