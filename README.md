# Boligradar

Finds and compares homes for sale in Denmark. It runs on your own computer, and your searches, budget and collected listings stay there.

Status: milestone 1 is in progress.

## Start

You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer.

```bash
npm --prefix web ci && npm --prefix web run build
uv run boligradar collect --postcode 8000    # collect homes for sale, slowly, from danbolig
uv run boligradar serve                      # then open http://localhost:8765
```

Your data lives in a folder outside this repository. `serve` prints where. Set `BOLIGRADAR_DATA` or `--data` to move it.

## Documents

- [Specification](SPEC.md)
- [Milestone 1](tickets/m1-walking-skeleton/PRD.md)
- [Guide for coding agents](AGENTS.md)

Licence: [MIT](LICENSE).
