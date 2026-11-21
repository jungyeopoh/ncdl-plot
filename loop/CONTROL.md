# Loop control — the PI's single switch

Any session reads this file first at every wake-up (after `git pull`). The PI can change it in any chat
("루프 멈춰", "재개", "다음은 템플릿 먼저") or directly on GitHub; the session that hears it edits this file and pushes.

state: run            # run | pause | stop
runner: CAU work PC   # the only session that runs the loop (device name filled in by that session)
interval_min: 10      # minutes between wake-ups
focus: F-009..F-014 (being done in the home-PC chat 2026-11-22 07:40; pull first)  # optional: what to do first, e.g. "F-008 templates from the PPT figure sets"
