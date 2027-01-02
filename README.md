# pi-setup

Personal [pi](https://pi.dev) setup. Developed with various local LLMs.

```bash
python3 install.py   # install everything
python3 verify.py    # verify (exit 0 = PASS)
```

This setup installs few extensions, and also removes extensions I have tried in the past, and found out that they aren't working for me. It also configures things way I want. This repository is mainly for myself, to share my setup between several computers I use, but feel free to use and make your own modifications for your own needs and preferences. 

I have fine tuned things to make it possible to run long and pretty complex tasks with decent size local models. For extensions and features, here is most relevant things that help to keep AI to focus on task even with pretty short (100k token) context. 

## pi-capitals-context

Any file or folder named in ALL_CAPS — uppercase letters, digits, underscores only (e.g. `STATUS.md`, `MY_RULES/`) — is injected into the system prompt every turn. Root files must be `.md`; inside folders `.md`, `.txt`, `.yaml`, `.yml`, `.json`, `.toml` load. Global files live in `~/.pi/CAPS/`. `/caps` toggles them. Context lives in files, not chat history.

If you are running with short context, do not make everything ALL_CAPS, but instead have reminder in TASK.md telling where specs are. If context is filled with long specification and other instructions, there won't be room for work. 


## pi-compact-recovery

After context compaction, injects a reminder to re-read the state file and check the mission in `TASK.md`. `TASK.md` (loaded via CAPS) tells the agent to keep `task-state.md` as a replaceable dashboard of current state, decisions, and next steps. `/compact-recovery enable` / `/compact-recovery disable` turns the message on or off.

Example: [example-TASK.md](https://github.com/tavasti/pi-compact-recovery/blob/master/example-TASK.md)

Note that message will be processed when agent stops, so in long run with multiple compactions, agent can see multiple of those messages at the end.  
