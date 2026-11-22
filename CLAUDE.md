# NCDL Plot — instructions for Claude

- Talk to the PI (Jungyeop Oh) in Korean. Code, comments and file names in English.
- This repo is improved by an autonomous loop: follow `loop/PROTOCOL.md`; state in `loop/STATE.md`,
  work items in `loop/BACKLOG.md`, PI feedback in `loop/FEEDBACK.md` (and in chat).
- Loop commits go to the `nightly` branch; `main` moves only when the PI approves (weekly review).
- Structure and where each change goes: `docs/ARCHITECTURE.md` (import rule tested by tests/test_layers.py).
- Style rules: `docs/STYLE_RULES_v0.1.md`. Never change default style values without PI approval
  (put before/after figures in `loop/PROPOSALS.md`).
- Every change: `python -m pytest -q` and `python tools/bench.py` must pass; look at `benchmarks/out/gallery.png`.
- Plan doc (keep in step with decisions): https://claude.ai/artifact/KvHi2HpmMXguwE4CPRWSBf
