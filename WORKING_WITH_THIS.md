This is documentation how user wants his pi.dev installed and configured.

Now this project describes two separate pi installs, install.md for normal and gentleman-install.md now experimented, new setup.

When ever changes to this is made, document has to fully cover how to get desired state from any state.  When some plugin/addon/whatever is removed, removal of it has to be explicitly stated in document because most likely some other computer installed based on these instructions has that installation. And state.md has to reflect all the changes, so that AI agent knows history what is done before.

If it is unclear which one of document you should be working in this computer, ask. Do not guess!

You are not supposed to make git commits unless explicitly requested.

Use test_pi.py you have made to verify that your installation is properly done and successfull.

## Open Investigations (2026-07-26)

Context: Qwen3.6-27B, 85k context. Questioning whether gentle-pi helps or hurts.

Details per topic, these all are now done:

- Topic A (dependency audit): `tmp/investigation-topic-a.md` → output `tmp/gentle-pi-audit.md`
- Topic B (fork feasibility): `tmp/investigation-topic-b.md` → output `tmp/fork-analysis.md`
- Topic C (config testing): `tmp/investigation-topic-c.md` → output `tmp/config-testing.md`

And in B, work resulted also tmp/sdd-replacement-analysis.md

Now it is time to read all those analysis, and think what we should actually do. 

