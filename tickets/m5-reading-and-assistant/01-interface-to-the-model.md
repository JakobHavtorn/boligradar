# 01: Ask a model through one interface

**What to build:** One interface that sends a prompt, photos, a schema and tools to a model, through Claude Code.

**Blocked by:** nothing

**Status:** ready-for-agent

- [ ] `extraction` has the interface of the specification under "Running the model": an own system prompt, the prompt, photos, a schema and tools together, a time limit, the progress, and a way to stop
- [ ] Claude Code runs with `--restricted`, `--tools ""`, `--strict-mcp-config`, no setting sources and our own `--system-prompt`, in an empty folder, and stores no session. A test checks these arguments
- [ ] The prompt goes through standard input, so that no listing text is on a command line
- [ ] A clear reason for each fault: the program is missing, nobody is signed in, the limit of the subscription is reached, the reply does not fit, the time is up
- [ ] The settings name the harness, its configuration folder, the model for reading, the model for the assistant and the most readings per day. The model is off until the user switches it on. So the shell that starts Boligradar never decides which account gets the data
- [ ] Before the first use, the page names the provider, the account, and which data goes there
- [ ] Each call is stored with its harness, model, prompt version, schema version, time and cost. The page shows the total of today
- [ ] Claude Code tells the model the email address of the account. No answer that holds it is stored or shown
- [ ] Tests use a fake program. No test calls a model
- [ ] The demo has an invented model, so that all later parts can be tried without one
