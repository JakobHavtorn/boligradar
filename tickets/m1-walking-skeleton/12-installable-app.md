# 12: Open Boligradar like an app

**What to build:** Boligradar has its own icon and window, and starts by itself when the user signs in to the computer. No terminal is needed after the first setup.

**Blocked by:** m1-11

**Status:** ready-for-agent, after m1-11, `m3-13` and `m5-20`

The page becomes a web app that a browser can install (a PWA). It stays the same page on the same local server. Electron and Tauri are left out: they must be packaged with the Python server, and they help only when we give the tool to people who do not use a terminal.

The window:

- [ ] The page has a manifest with a name, a start address and icons of our own. Chrome offers to install it, and Safari has "Add to Dock"
- [ ] It opens in its own window. Links to agents and registers open in the browser
- [ ] The header has "Back" where the user needs it, because the window has no buttons of a browser
- [ ] The page still works in an ordinary tab, and nothing asks the user to install it more than once
- [ ] When the server does not run, the window says "Boligradar is not running" and how to start it, in place of an error of the browser. Only this one page is stored for that. No homes, searches or answers of the API are, and an update of the program is seen at once
- [ ] The rule that the page loads only from this computer (`Content-Security-Policy`) stays

Starting by itself:

- [ ] `boligradar autostart on`, `off` and `status`. It is off until the user switches it on
- [ ] On macOS it makes a LaunchAgent for this user, and on Linux a service of systemd for this user. No rights of an administrator are needed
- [ ] It starts with the same data folder that the user has now, and listens on this computer only, as `serve` does
- [ ] Programs that start this way get a short `PATH`. Claude Code, opencode and `uv` are found anyway, or the page says which one is missing
- [ ] When the port is taken by a Boligradar that runs, the second one ends quietly. When another program has it, the user is told
- [ ] After a crash it starts again, but not over and over. There is a log file with a limited size, without keys, budgets or addresses
- [ ] `off` removes all that `on` made

With `m2-15`, a tool that always runs also keeps its homes fresh.

- [ ] Somebody has done the first setup on a Mac by the text in `README.md`, in Chrome and in Safari, and restarted the computer. What went wrong stands here
