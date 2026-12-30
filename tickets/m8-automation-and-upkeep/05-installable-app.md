# 05: Open Boligradar like an app

**What to build:** Boligradar has its own icon and window, and starts by itself when the user signs in to the computer. No terminal is needed after the first setup.

**Blocked by:** m8-01, m8-02, m5-20

**Status:** done, apart from the last point. It needs a person with a Mac, Chrome and Safari

The page becomes a web app that a browser can install (a PWA). It stays the same page on the same local server. Electron and Tauri are left out: they must be packaged with the Python server, and they help only when we give the tool to people who do not use a terminal.

The window:

- [x] The page has a manifest with a name, a start address and icons of our own. Chrome offers to install it, and Safari has "Add to Dock"
- [x] It opens in its own window. Links to agents and registers open in the browser
- [x] The header has "Back" where the user needs it, because the window has no buttons of a browser
- [x] The page still works in an ordinary tab, and nothing asks the user to install it more than once
- [x] When the server does not run, the window says "Boligradar is not running" and how to start it, in place of an error of the browser. Only this one page is stored for that. No homes, searches or answers of the API are, and an update of the program is seen at once
- [x] The rule that the page loads only from this computer (`Content-Security-Policy`) stays

Starting by itself:

- [x] `boligradar autostart on`, `off` and `status`. It is off until the user switches it on
- [x] On macOS it makes a LaunchAgent for this user, and on Linux a service of systemd for this user. No rights of an administrator are needed
- [x] It starts with the same data folder that the user has now, and listens on this computer only, as `serve` does
- [x] Programs that start this way get a short `PATH`. Claude Code, opencode and `uv` are found anyway, or the page says which one is missing
- [x] When the port is taken by a Boligradar that runs, the second one ends quietly. When another program has it, the user is told
- [x] After a crash it starts again, but not over and over. There is a log file with a limited size, without keys, budgets or addresses
- [x] `off` removes all that `on` made

With `m8-04`, a tool that always runs also keeps its homes fresh.

- [ ] Somebody has done the first setup on a Mac by the text in `README.md`, in Chrome and in Safari, and restarted the computer. What went wrong stands here

## How it works

- `web/public` has the manifest, the icons, `worker.js` and `not-running.html`. `web/icons.py` draws the icons from one set of shapes. The server gives these files by name only, with their type. Each other path is a view of the page, so no other file of the folder can be read.
- The worker answers a page load from the server. Only when the server does not answer does it give `not-running.html`, which it stores at install. It does not touch requests of the API.
- "← Back" shows in the window of the app only: `display-mode: standalone`, or `navigator.standalone` in Safari.
- `serve` first asks `/api/about` on its port. Boligradar answers it, so a second start ends with 0. Another program on the port gives a message. A start by the system then ends with 0 too, because a new start would not help.
- After a crash, launchd (`KeepAlive.SuccessfulExit = false`) or systemd (`Restart=on-failure`) starts it again. `StartGuard` ends it with 0 after 5 starts in 10 minutes, and systemd has the same limit.
- The log is `logs/boligradar.log` in the data folder, in two files of at most 1 MB. It has warnings, faults and tracebacks. The program writes no key, budget or address in a message.
- We could not install the app in a real browser here. What stays to check by hand: the offer to install in Chrome, "Add to Dock" in Safari, and a restart of the computer.
