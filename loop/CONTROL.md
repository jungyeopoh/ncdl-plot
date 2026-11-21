# Loop control — the PI's single switch

Any session reads this file first at every wake-up (after `git pull`). The PI can change it in any chat
("루프 멈춰", "재개", "다음은 템플릿 먼저") or directly on GitHub; the session that hears it edits this file and pushes.

state: run            # run | pause | stop
runner: home-PC chat (DESKTOP-81NHPS8) until 2026-11-22 09:30 KST (its note: per PI 07:46) AND CAU work PC (device "jungyeop", per PI 07:27 in the CAU chat); PI asked to pick one. Until then both run, split by item:
claims: CAU = F-008 (Origin templates from the PPT sets), B-016/B-029/B-030/B-031 (Keithley); home = all other items
interval_min: 10      # minutes between wake-ups
focus: CAU: F-008 then Keithley follow-ups; home: self-directed until 09:30  # pull --rebase before every cycle
