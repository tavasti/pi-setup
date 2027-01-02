# pi-setup

Personal [pi](https://pi.dev) setup. Developed with various local LLMs.

```bash
python3 install.py   # install everything
python3 verify.py    # verify (exit 0 = PASS)
```

## pi-capitals-context

Any file or folder named in ALL_CAPS — uppercase letters, digits, underscores only (e.g. `STATUS.md`, `MY_RULES/`) — is injected into the system prompt every turn. Root files must be `.md`; inside folders `.md`, `.txt`, `.yaml`, `.yml`, `.json`, `.toml` load. Global files live in `~/.pi/CAPS/`. `/caps` toggles them. Context lives in files, not chat history.

## pi-compact-recovery

After context compaction, injects a reminder to re-read the state file and check the mission in `TASK.md`. `TASK.md` (loaded via CAPS) tells the agent to keep `task-state.md` as a replaceable dashboard of current state, decisions, and next steps. `/compact-recovery enable` / `/compact-recovery disable` turns the message on or off.

Example: [example-TASK.md](https://github.com/tavasti/pi-compact-recovery/blob/master/example-TASK.md)
