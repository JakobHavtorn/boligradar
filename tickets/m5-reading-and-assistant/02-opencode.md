# 02: Ask a model through opencode

**What to build:** opencode as the second harness behind the same interface.

**Blocked by:** m5-01. Nothing waits for it

**Status:** done

Tried with opencode 2.6.7 against a local stand-in for a provider:

- With one rule that denies all, it has no tools. With one more rule, it has only ours.
- It has no option for a schema, and it always stores the session.
- Without `--title`, it sends the prompt a second time to make one.
- It adds the instructions of the user to the prompt, unless it gets its own configuration folder.

- [x] First: does the sign-in work with a separate configuration folder? If not, this ticket says so and stops
- [x] It runs with `--standalone`, `--title`, the rule against all tools, its own configuration folder, and without the instructions of Claude Code
- [x] The stored session is removed after each call
- [x] The reply is checked against the schema, and asked again at most twice
- [x] The user names the provider and the model. There is no default, because a program can have several providers, such as one of an employer

## Answers

- The sign-in works with a separate configuration folder. opencode keeps the result of `opencode auth login` in its data folder. Providers and plugins that the user describes in `opencode.json` do not come along. So `config_folder` names the folder with that file, and we copy only the providers.
- The two models must have the same provider, and the harness refuses a model of any other. The user allows one account.
- A test command without `--standalone` talks to the background service, which has the settings of the user. Such a test says nothing about ours.
