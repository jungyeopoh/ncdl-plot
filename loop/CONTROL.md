# Loop control — the PI's single switch

Read first in every run. The PI changes it in any chat ("루프 멈춰", "재개", "다음은 템플릿 먼저") or on GitHub;
the session that hears it edits this file and pushes.

state: run            # run | pause | stop  (PI 12/09 14:47: resumed with the ncdl-plot-loop skill)
mode: on-demand       # one run (30-60 min) each time the PI calls the ncdl-plot-loop skill; no scheduled wake-ups
                      # unless the PI asks for one (then create it with send_later / create_trigger and note it here)
runner: whichever chat session the PI calls the skill from (claude.ai project "NCDL_플랏툴"). Only one run at a time.
planner: Claude Fable 5.2 (picks 1-3 items per run); implementer: Claude Opus 5.5, effort high (xhigh for complex items)
pi_folder: C:\Users\PC\Desktop\_Claude작업공간 (device desktop-108s0t0); PI samples in _General\ncdl_plot_Example
builds: only when the PI asks
focus: (PI 12/09) goal = figure + raw data -> preset that reproduces it -> Origin-style adjustment window -> easy export.
       Open UI items: O-026 legend entries, UI-04 text helper rest, UI-05 axis fonts, UI-03 drag, O-025 copy format, O-024 data reader.
       P-6/P-7/P-8 need the PI's pick.
