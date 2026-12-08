# PonyLeague weekly

Weekly round-up for the PonyLeague (Sleeper weekly-redraft PPR). Published with GitHub Pages from `docs/`.

## Each week
1. Type the week's captains on the sheet's Scores tab, then run PonyLeague > Fill week from Sleeper (`sleeper-fill.gs`).
2. `python3 build.py fetch`
3. Export the sheet as .xlsx to `sheet/ponyleague-2026.xlsx` (not committed).
4. `python3 build.py build WEEK` writes a DRAFT to `out/week-WEEK.html` (plus images and paste rows). Edit `copy/week-WEEK.json` to change the headline, intro or add a commissioner note, then rebuild.
5. After review: `python3 build.py publish WEEK` copies it into `docs/`. Commit and push to go live.


Totals = Sleeper team points + the captain's points again. Captains are declared in the Sleeper league chat.
