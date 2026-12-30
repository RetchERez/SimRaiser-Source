# SimRaiser v1.2 verification

Build from your verified clean ActRaiser USA ROM with `tools/build_candidate.py`. Gameplay uses native 65816 code and does not require scripts.

For diagnostics, put official Mesen 2.1.1 at `tools/mesen/Mesen.exe`. The tested executable SHA-256 is `d2eb03c2590c648bf329f127ebcfefd70130e7690a9e2ccdba8616faea1fe96b`. Planner screenshot checks additionally use Pillow (tested with 12.3.0). Test runtimes and save copies stay under `playtest/`.

Current entry points accept explicit ROM, Mesen starter state and save paths:

- `rebuild_campaign_checks.py`: current town/story native boundary and focused combat/preview fixtures. `--suite all` runs 1,921 checks. Three obsolete immediate-admission/mandatory-food fixtures are excluded; walking settlement and optional food use the current planner and food-policy suites. These are synthetic checks.
- `rebuild_planner_checks.py`: controls, footprints, native VRAM-derived road ports, quiet HUD, placement feedback and hourglass admission. The house admission case needs native growth credits, so its starter must first earn enough souls through ordinary combat.
- `rebuild_action_checks.py`: twelve native menu/action-entry/controller cases. Its input must be the native **Fight category** menu, not the To Move category.
- `rebuild_save_checks.py` and `rebuild_save_payload_oracle.py`: native Save/Continue and extension compatibility, including an independent semantic/native-record oracle.
- `rebuild_towns_runner.py`: native town entry and actual controller placement/admission. Only explicit gameplay observations can establish success; process completion is insufficient.
- `ctest_angel_trace_runner.py`: a read-only planning/combat observer and real controller bot for the Fillmore progression scenario.

Use a fresh `--prefix` for each run. Reports record ROM, input state, SRAM and diagnostic script hashes. Disclose synthetic eligibility, resources, CPU fixtures, monster suppression or assisted action setup when used. Preserve failed setup runs separately from accepted results.

The current `TEST_REPORT.txt`, `v1_2_testing.txt` and JSON evidence define verified scope. `maxpop_layouts.py` prepares native-map layouts, `maxpop_run.py` observes actual settlement, `maxpop_oracle.py` independently checks samples/records/audio, and `maxpop_save_checks.py` plus `maxpop_reload_counter.py` verify native cold saves and restored counts. `growth_access_contracts.lua` and `arrival_growth_contracts.lua` test the installed gates. `test_building_counter.py` covers placement/removal digit transitions. `prepare_v12_release.py` verifies 56 staging gates. A finite suite does not establish an unassisted start-to-ending campaign or universal balance. Historical artifacts retain their versions and hashes.
