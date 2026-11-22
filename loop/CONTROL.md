# Loop control — the PI's single switch

Any session reads this file first at every wake-up (after `git pull`). The PI can change it in any chat
("루프 멈춰", "재개", "다음은 템플릿 먼저") or directly on GitHub; the session that hears it edits this file and pushes.

state: pause          # run | pause | stop
runner: CAU work PC (device "jungyeop", per PI 07:27 in the CAU chat). The home-PC chat (DESKTOP-81NHPS8) stopped at 2026-11-22 09:30 KST as the PI asked (07:46); it does not wake up again.
claims: all open items are free for the CAU session (home claims released at 09:30)
interval_min: 10      # minutes between wake-ups
focus: PI is trying the Windows build (Actions run 44966423106, commit 373d398). Resume when the PI says 재개 in chat; first item then: PI feedback from trying the program  # pull --rebase before every cycle
