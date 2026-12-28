# 01: Ask a model through one interface

**What to build:** One interface that sends a prompt, photos, a schema or tools to a model, through a program that the user already has.

**Blocked by:** nothing

**Status:** ready-for-agent

- [ ] `extraction` has the interface of the specification under "Running the model", and two implementations: Claude Code and opencode
- [ ] Claude Code runs without its own tools, and without the instructions, plugins, hooks and servers of the user. It runs in an empty folder, and stores no session
- [ ] opencode runs with the same limits. If it cannot enforce a schema, the reply is checked, and asked again at most twice. If its own tools cannot be taken away, it is not offered, and this ticket says so
- [ ] The prompt goes through standard input, so that no listing text is on a command line
- [ ] A time limit, and a clear reason for each fault: the program is missing, nobody is signed in, the limit of the subscription is reached, the reply does not fit
- [ ] The settings name the harness, the model for reading, the model for the assistant and the most readings per day. The model is off until the user switches it on
- [ ] The page has the switch. It says which texts go to which provider, before the first use
- [ ] Each call is stored with its harness, model, prompt version, schema version, time and cost. The page shows the total of today
- [ ] Tests use a fake program. No test calls a model
- [ ] The demo has an invented model, so that all later parts can be tried without one
