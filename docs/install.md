# Install

How to start Boligradar, open it like an app, and where your data lives.

You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer. Boligradar works on Linux, and on macOS 15 or later with an Apple processor. The route planner is a ready program only for those.

```bash
npm --prefix web ci && npm --prefix web run build
uv run boligradar serve                      # then open http://localhost:8765
```

`uv run boligradar --data <folder> serve --demo` uses invented homes and sends no request to a real source.

## The data folder

Your data lives in a folder outside this repository. `serve` prints where. Set `BOLIGRADAR_DATA` or `--data` to move it. It holds the database, the settings, the keys, the map, the roads, the documents and the backups.

## Open it like an app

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
