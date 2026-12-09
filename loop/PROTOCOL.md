# Improvement loop protocol

**Since 2026-12-09 the loop runs as the `ncdl-plot-loop` skill:** one run of 30-60 min each time the PI calls it,
planned by Claude Fable 5.2 (1-3 items) and implemented by Claude Opus 5.5 (effort high/xhigh), checked, committed
to `nightly`, logged and reported in Korean. No scheduled wake-ups unless the PI asks. The sections below on
wake-ups, intervals and runners are kept for history; cycle rules, gates and the Never list still apply.


The PI wants hands-off progress until they give feedback. Each wake-up runs cycles until
its budget is used, then schedules the next wake-up. Talk to the PI in Korean; code in English.

## Before the first cycle of a wake-up
- **Read `loop/CONTROL.md` first** (after `git pull --rebase origin nightly`):
  - `state: pause` -> do no cycles; schedule one check in 60 min. `state: stop` -> do no cycles, schedule nothing.
  - `runner` is another computer/session -> do no cycles and schedule nothing (answer the PI only).
  - `focus` set -> that item goes first.
  - When the PI asks in chat to pause/resume/change focus or interval, edit CONTROL.md, commit and push.
- Only ONE session runs the loop. A session taking over first disables the other session's pending
  wake-up (`list_triggers`, name "NCDL Plot loop wake-up" -> `update_trigger enabled=false`).
- `git pull --rebase origin nightly` before each cycle (another session may have pushed).
- Repo at `/home/claude/ncdl-plot`. If it is missing (container reset), restore:
  `git clone /mnt/user-data/outputs/ncdl-plot.bundle /home/claude/ncdl-plot && pip install -e /home/claude/ncdl-plot --break-system-packages`
  (and from GitHub `ncdl-plot` once connected).
- New PI feedback (chat or `loop/FEEDBACK.md`) -> one backlog item per line (`F-###`, top priority).
- GitHub: `jungyeopoh/ncdl-plot` (connected). If the local repo is missing: `add_repo` (push access), clone into
  `/home/claude/ncdl-plot`, checkout `nightly`. Push `nightly` after every committed cycle
  (`git -c push.negotiate=true push origin nightly`).

## One cycle
1. **Load:** `loop/STATE.md`, top unblocked item in `loop/BACKLOG.md`, last lines of `loop/LOOP_LOG.md`.
2. **Implement** one item as a small change (about 300 lines or less) with tests.
3. **Gates (all must pass):** `python -m pytest -q`; `python tools/bench.py` has no FAIL;
   R7a image-diff thresholds hold (tests/test_gates.py).
4. **Look:** open `benchmarks/out/gallery.png` and every new figure. Score each 0-5 on:
   overlap (legend/labels on data), Origin likeness (vs docs/style_examples), paper-ready at 1-column size.
   New problems found -> backlog items.
5. **Decide:** gates pass and no score drop -> `git commit` (attribution lines). Otherwise revert
   (`git checkout -- . && git clean -fd ncdlplot tests`) and log why. Same item fails 3 times -> `blocked`, add a PI question.
6. **Record:** one line in `loop/LOOP_LOG.md`; update `loop/STATE.md` (version, gates, next 3).
   Refresh the backup: `git bundle create /mnt/user-data/outputs/ncdl-plot.bundle --all`.

## After the cycles
- Something visible changed -> short Korean progress note to the PI + gallery image (SendUserFile).
- Keep the plan doc (https://claude.ai/artifact/KvHi2HpmMXguwE4CPRWSBf) in step when scope or decisions change.
- First wake-up after 07:00 KST: `reports/YYYY-MM-DD.md` (changes, before/after gallery, scores,
  blocked items, up to 5 PI questions, pending proposals) + push notification.
- Schedule the next wake-up with `send_later` (about 10 min; longer if usage limits interrupt) unless the PI said stop.

## Never
- Commit PI data: figure-set PPTs and raw instrument files stay in `samples/private/` (git-ignored).
  Tests use synthetic look-alike files in `samples/synthetic/`.
- Change STYLE_RULES defaults or other default style values -> `loop/PROPOSALS.md` with before/after figures.
- Create or alter measured data. Synthetic test files carry a `# SYNTHETIC` line and live in `samples/synthetic/`.
- Delete PI files, push to `main` of a shared remote without PI approval, upload data anywhere.
