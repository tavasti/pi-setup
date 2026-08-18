This is documentation how user wants his pi.dev installed and configured.

install.md describes the setup. Changes must fully cover how to get desired state from any state — removals must be explicit.
state.md must reflect all changes so AI agents know history.

## DEVELOPMENT WORKFLOW

All development happens in `~/git/`. `~/.pi/` is the installation target.

### The cycle: develop → copy → test → deploy

1. **Develop** in `~/git/pi-something/` — this is the only place for edits
2. **Copy** from `~/git/pi-something/` to the corresponding `~/.pi/` path for testing
3. **Test** using `test_pi.py` or manual Pi sessions
4. Repeat steps 2–3 until done
5. **Ask the user** to commit and push from `~/git/pi-something/`
6. **After user confirms** the push is done, do a **clean deployment** from the real GitHub remote into `~/.pi/` — never leave a copy-paste test version installed

This means `~/.pi/` is READ-ONLY for direct edits but WRITE-OK for copy deployments (steps 2 and 6).

### HARD RULES — NO EXCEPTIONS

#### NEVER edit source code in ~/.pi/ directly

Always edit source code in `~/git/` and copy to `~/.pi/`. Never open a `.ts`, `.js`, `.md`, or other source file under `~/.pi/agent/` and make changes.

**Exception: config files** — editing `.json` config files (e.g. `config.json`, `loop-police.json`, `settings.json`) under `~/.pi/` is allowed. These are tuning parameters, not code.

#### NEVER do git operations under ~/.pi/

- **NO git operations** (commit, push, pull, fetch, merge, rebase, remote set-url) under `~/.pi/`
- `~/.pi/agent/git/` and `~/.pi/agent/npm/` contain clones — treat them as deployed artifacts, not working copies

#### Do not make git commits unless explicitly requested

This applies everywhere, not just under ~/.pi/.

#### You cannot push to any remote — don't try

You have no git credentials. Any push will fail and no workaround you can implement will fix it.
If code needs to be pushed, ask the user to do it. NEVER work around auth failures by changing remote URLs, switching protocols (HTTPS↔SSH), or modifying git config.

Use test_pi.py to verify installation is properly done and successful.
