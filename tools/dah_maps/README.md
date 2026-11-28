# Dah map art generator

Renders the illustrated minimaps / pause maps from the game's own room geometry in `oot.o2r`
and writes `Dah_Map_Art.o2r` (install into the test folder `mods/`, highest priority).

- Paths at the top of `gen.py` / `pausefit.py` point to the oot.o2r copy and this repo's `soh/` sources.
- `python3 run_all.py pause dmm owm icons` → `out/` (+ `_prev_*.png` previews), then zip `out/` (skip `_prev*`, `*.json`).
- Regenerate `soh/src/overlays/misc/ovl_kaleido_scope/dah_map_art.h` from `out/pause_meta.json` + `out/ow_bounds.json` if pause layers change.
- Textures use the LUS v1 raw header (64-byte header + type,w,h,flags=1,hByteScale,vPixelScale,size).

## Next polish round (Dah's list)
1. Use Reloaded HD textures in the renders.
2. Cleaner shapes (drop small decorations, sharper room edges).
3. Water / lava / poison from the game's own data (animated-material segments) instead of per-scene guesses.
4. Door markers, and a clear "not visited yet" look for rooms (dark, like the original map) vs visited rooms.
Later: child/adult-specific Skulltula and heart piece counters.
