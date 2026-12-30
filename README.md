# SimRaiser source (v1.2)

**Only want to play? Get the finished patch here: [SimRaiser](https://github.com/RetchERez/SimRaiser-Patch/releases/latest).** This is the source code of version 1.2; the patch has moved on since then.

By Retch.

A native SNES ActRaiser (USA) city-planning hack. The player places the town while an autonomous Angel defends it. No gameplay Lua is needed.

## Build

Use a clean, unheadered 1 MiB ActRaiser (USA) ROM:

- CRC32: `EAC3358D`
- SHA-1: `E8365852CC20178D42C93CD188A7AE9AF45369D7`

Run `python tools/build_candidate.py "path/to/ActRaiser (USA).sfc" v1_2`.
The builder validates the clean base, checks every overwritten byte, prevents injected-code overlap, updates the SNES checksum, and verifies the IPS round trip. Output is `candidate_v1_2/`; keep its IPS inside `patch_only/`.

The current [public v1.2 release](https://github.com/RetchERez/SimRaiser-Patch/releases/tag/v1.2) contains only the IPS and README.txt. The patched ROM is 2 MiB, uses 32 KiB SRAM, has CRC32 `63EF45A9` and SHA-256 `d48e734b1d5ad8b54dff7bed7ec08859a358d384a4e04fb0c42b79d194ee337b`. This repository holds the source behind it.

v1.2 fixes growth exhaustion after all four lairs are sealed, and adds a right-aligned BUILDINGS n/128 counter to the existing two-row HUD. All six prepared late-game towns admit twelve actual families to their caps, then retain population, vacancy, buildings and roads through native Save/cold Continue/reentry. See the [bug report](docs/v1_2_bug_report.txt).

The final build passes 56 staging gates with fresh Mesen maximum-population, growth/arrival, counter, placement, bridge, planner, food/progression, action-entry, save, ownership and timing checks. The six cap runs use prepared late-game layouts rather than six new campaigns from population two. See [testing](docs/v1_2_testing.txt) for counts, setup and limitations. Historical campaign branches retain their hashes. Native monsters/disasters remain destructive. Finite tests do not promise zero bugs or universal balance.

## Play

- D-pad moves the independent cell cursor; the camera follows the cursor.
- SELECT or L+R toggles Build mode; the native menu also offers Build.
- L/R chooses an unlocked native structure or decoration. A applies it. B leaves Build.
- Hold A and move to paint roads. Clearing an occupied house requires a brief hold.
- X acknowledges an unlock notice. X/Y never place buildings or change tools.

Building is free. Native miracles keep their normal SP requirements. Houses start empty. At the hourglass, native villagers walk along connected roads and occupy a home on arrival, with the original growth/build cue. Native growth credits and story holds remain. Food is optional for ordinary progression and extends the population ceiling toward full development. Existing homes retain their tier until rebuilt. The town does not build structures automatically. Rivers and the temple are protected; bridges require their native unlock. Native-art previews show valid placements in green and blocked footprints in red.

## Testing and recovery

`tools/` contains Mesen diagnostic/controller harnesses. Their Lua files are test tooling, not gameplay dependencies. Tests use isolated emulator folders and save copies. Synthetic native routine checks and assisted setups must be disclosed separately from natural progression.

The source was recovered from project-specific October tool records, reconstructed without running recorded shell commands, and rebuilt against the verified base. Local session records, clean ROMs, user saves and emulator binaries are excluded from Git.

Historical packages retain their versions and hashes. Tests and packaging must use the current emitters and v1.2 verification manifest. Existing v1.0/v1.1 battery saves are compatible through native Progress Log/Continue; back up saves and avoid carrying emulator states across ROM versions. Native action stages remain part of the adventure.

---

Unofficial fan project. Ownership, reuse and warranty: [legal notice](LEGAL.md)

*AI-Directed by Retch
