# r564 map tiers (native)

Sources for the check build `MAPLE_R564_MAPTIERS` (world -> nation -> area atlas, Mondstadt
boss entrances moved to the author's map, level no longer blocks movement).

- `../atlas-ui.lua`, `../atlas-render.lua`, `../atlas-handlers.lua`, `../../r564-atlas-tiers.mjs`: MapleView / MapleLogic004 patches.
- `build_atlas.py`, `atlas_art.py`: draw the 69 maps from the official tiles (needs the tile cache under `MAPLE_OUTPUTS`).
- `patch_graph.py`, `graph_patch.lua`, `pack_tables.py`: graph edits and packed tables.
- `../build.mjs`, `../verify_maptiers.py`: were run from `outputs/maple-native-r564-map-tiers/` (they expect `tools/` and `work/` beside them).
