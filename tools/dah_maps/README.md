# Dah map art generator

Renders the illustrated minimaps / pause maps from the game's own room geometry in `oot.o2r`
and writes `Dah_Map_Art.o2r` (install into the test folder `mods/`, highest priority).

- `DAH_OOT` = path to oot.o2r, `DAH_HD` = zip of HD textures (`<texture path>.png`, max 128 px, taken from the
  Reloaded pack's `alt/` files), `DAH_OUT` = output folder. Needs numpy, Pillow, scipy.
- `art.py` renders (floor shape from collision, water boxes, hazard floors); `scene.py` reads collision and doors.
- `python3 run_all.py` → `out/` (+ `_prev_*.png` previews), then zip `out/` (skip `_prev*`, `*.json`).
- Textures use the LUS v1 raw header (64-byte header + type,w,h,flags=1,hByteScale,vPixelScale,size).
- `run_all.py` also rewrites `dah_map_art.h` (layers, doors, alignment).

## Known weak spots
- Shadow Temple alignment is poor on some floors; areas with no ground found are drawn as plain stone.
- Door markers are for normal (not Master Quest) dungeons. Corner-minimap door ticks are static.

Later: child/adult-specific Skulltula and heart piece counters.
