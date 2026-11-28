# Dah map art generator

Renders the illustrated minimaps / pause maps from the game's own room geometry in `oot.o2r`
and writes `Dah_Map_Art.o2r` (install into the test folder `mods/`, highest priority).

- `DAH_OOT` = path to oot.o2r, `DAH_HD` = zip of HD textures (`<texture path>.png`, max 128 px, taken from the
  Reloaded pack's `alt/` files), `DAH_OUT` = output folder. Needs numpy, Pillow, scipy.
- `art.py` is the painting style; `paint.py` clips it to the original floor shapes, repairs holes/black blobs and
  draws outlines; `scene.py` reads collision and doors.
- Run from this folder: `python3 run_all.py` (targets: pause dmm owm icons header), then zip the output
  (skip `_prev*`, `*.json`).
- Textures use the LUS v1 raw header (64-byte header + type,w,h,flags=1,hByteScale,vPixelScale,size).
- `run_all.py header` rewrites `dah_map_art.h` (layers, outlines, door spots). The exe and the pack must match.

## In game
- Pause map: original visited/dungeon-map rules; door markers read live (Master Quest included).
- Corner minimap: door markers for the current room, only with the dungeon map. Display only.

## Known weak spots
- Room art is slightly stretched to fit the original shapes; gaps are filled with floor texture.
- Some Shadow Temple rooms are dark.
- Master Quest doors with no normal-quest equivalent are placed by calculation, so may sit slightly off.

Later: child/adult-specific Skulltula and heart piece counters.
