# Loop control — the PI's single switch

Any session reads this file first at every wake-up (after `git pull`). The PI can change it in any chat
("루프 멈춰", "재개", "다음은 템플릿 먼저") or directly on GitHub; the session that hears it edits this file and pushes.

state: run            # run | pause | stop
runner: CAU work PC (device "jungyeop", per PI 07:27 in the CAU chat). The home-PC chat (DESKTOP-81NHPS8) stopped at 2026-11-22 09:30 KST as the PI asked (07:46); it does not wake up again.
claims: all open items are free for the CAU session (home claims released at 09:30)
interval_min: 10      # minutes between wake-ups
focus: PI 08:57: no new features now; at the first CAU wake-up at/after 09:30 KST: check the Windows build of the latest nightly (self-test step), give the PI the download link, then set state: pause while the PI tries the program  # pull --rebase before every cycle
