# 06: Choose the account of the model on the page

**What to build:** The page "Model" lists the accounts on this computer, and the user changes to another one there.

**Blocked by:** m5-02, m8-02

**Status:** done

A person can have an account of their own and one of an employer. Before this, only `settings.toml` could name the folder with the sign-in, and a change needed a new start of the program.

- [x] The page lists the usual sign-in of Claude Code, one for each folder `~/.claude-*` that Claude Code has used, and each provider of opencode with a sign-in or a description
- [x] The user chooses an account and its two models, and allows it, with one press. It works at once and after a new start
- [x] Nothing goes to another account before the user allows it
- [x] The page can only choose what is on the list. It never names a folder or a program of its own
- [x] An account that does not work is left out. The page still says why the present one does not work
- [x] `settings.toml` names the account until the user chooses. When the user chooses that one again, a later change of the file counts
- [x] The page works by keyboard, and `--demo` has two invented accounts

## Notes

- **The usual folder:** Claude Code finds its usual sign-in only when `CLAUDE_CONFIG_DIR` is not set. With `CLAUDE_CONFIG_DIR=~/.claude` it finds none. So the settings can name that folder, and the program gets no variable.
- **Free models:** opencode has some without a sign-in. They are not on the list, because nobody chose them.
