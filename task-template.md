# Mission

Task: [your task description here]

Because you possibly will get context compaction and possible restart, you need to update file task-state.md so that you know where you are going, even after compaction or restart.

## task-state.md Rules (NON-NEGOTIABLE)

1. **No artificial limits**: Record everything relevant. Do not cap sections at arbitrary numbers.
   If the file gets long, trim only items that are truly outdated or superseded.

2. **Replace, don't append**: When updating task-state.md, think of it as a
   fixed-size dashboard — you REPLACE the whole file with the current state,
   you don't append to it. Old completed items get removed, not kept.

3. **Required sections** (keep these, prune content within them):
   - Mission (1-5 lines, never change)
   - Current Phase (what you're doing right now)
   - Progress (what you've done, mark done/doing/todo)
   - Discoveries (facts learned through trial, user constraints revealed during work — not content already in files you can re-read)
   - Decisions (choices made and their reasoning, not just the outcome)
   - Rejected Approaches (what was tried, why it failed, what was learned from the attempt)
   - Next Step (1-2 concrete next actions)

4. **Be specific**: Include exact error messages, file paths, port numbers, tool names, versions.
   "Port 5433 is staging, 5432 is production" not "use the right port".

5. **Include reasoning**: Not just what you decided, but why. Future you (post-compaction)
   needs to understand the choice, not just repeat it.

6. **Write immediately**: When you discover a fact, make a decision, or
   rule out an approach — write it to task-state.md NOW. Do not wait.
   Conversation memory is unreliable across compaction.

7. **Re-read before important work**: Read task-state.md before starting
   significant implementation or making architectural decisions.
