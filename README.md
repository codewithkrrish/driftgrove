# driftgrove

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

A little terminal toy that grows a landscape from a seed. Hills, trees,
clouds, rain, stars — all ASCII, all decided by one word you pick.
Same seed, same grove, every time. So a seed is shareable: send a friend
`monsoon-42` and they see the exact hills you saw.

I built it because I kept wanting something calm running in a spare
terminal while code compiled, and every ASCII toy I found either needed
a pile of dependencies or forgot its own scene the moment you closed it.
This one is pure standard library and remembers everything in the seed.

```
                                -
           ~----~             \ O / ~---~
                             - OOO -
                                O



   ^                         ^                ^
::\*/::::::::::::::^::::::::\*/:::           \*/       :::::::::
::\*/:::::::::::::\*/:::::^:\*/::::::^:::::::\*/::::::::::::::::
:::|::::::::::::::\*/::::\*/\*/:::::\*/::::::\*/::::::::::::::::
________:::::::::::|::::::|::|:::::::|::::::::|::::::::_________
,,  ,,. _______________________________________________. . '.. .
. ',,.',.... ..   .  ,'. ..  '. .' ..',..,.  .,  .,', . '.  .,. 
...,..  ' .. .... . ,.. ,.. .,.,.... ..'..'.......,'',.,,.. .  .
.., ... . ,.,. ..'..,' , ,.. .  .   . ...'. ., ,.'. .    .  ,.,,
,'.  .,  ..,''.' .. .  , . .. . .', ... ,. ,' .,,..., .. ,' ,, .
-- seed hello-grove · preset meadow · phase day · rain 0
```

That is `--seed hello-grove` at 64x18, unedited. In a real terminal it
animates: clouds drift, rain falls, stars twinkle.

## Install

```bash
pip install git+https://github.com/codewithkrrish/driftgrove.git
```

Or just clone and run it — there is nothing to install:

```bash
git clone https://github.com/codewithkrrish/driftgrove.git
cd driftgrove
python3 -m driftgrove --seed hello-grove
```

Python 3.10 or newer. No dependencies, on any platform. (On Windows the
animation needs `windows-curses`; without it you still get single frames
and exports.)

## Use it

```bash
driftgrove                              # random seed, animated
driftgrove --seed monsoon-42            # your grove, animated
driftgrove --preset pinewood --phase dusk
driftgrove --preset monsoon --rain 3    # crank the rain
driftgrove --seed hello-grove --once    # one frame, then exit (pipe-friendly)
driftgrove --list-presets
```

While it animates:

| Key | What it does |
| --- | --- |
| `←` `→` | wind, which pushes clouds and rain sideways |
| `↑` `↓` | more / less rain |
| `d` | cycle dawn → day → dusk → night |
| `space` | pause |
| `q` | quit |

### Presets

- `meadow` — gentle hills, a few trees, open sky (day)
- `pinewood` — steeper ridges packed with pines (dusk)
- `monsoon` — heavy rain over green hills (day)
- `nightgrove` — stars, a moon, dark tree lines (night)
- `highlands` — big bare hills, weather rolling in (dawn)

`--phase` and `--rain 0-3` override any preset, and `--width` /
`--height` resize the frame if your terminal is bigger than 96x28.

### Keep a frame

```bash
driftgrove --seed monsoon-42 --preset pinewood --export-png grove.png
driftgrove --seed monsoon-42 --preset pinewood --export-html grove.html
```

The HTML export is one self-contained page (no scripts, no external
files) you can send to anyone. The PNG is a small pixel rendering of the
same frame. Exports refuse to overwrite an existing file unless you pass
`--force`, and `--dry-run` tells you what would be written without
writing it. `--tick N` picks a specific animation moment to export.

## How it works

- `driftgrove/landscape.py` — the generator. Two sine-ridge hill lines,
  trees and stars placed by a seeded RNG, clouds and rain driven by an
  animation tick. Pure functions of `(seed, preset, phase, tick)`, so
  frames are reproducible and testable.
- `driftgrove/export.py` — HTML page writer and a hand-rolled PNG
  encoder (zlib + struct; no Pillow needed for a grid of rectangles).
- `driftgrove/cli.py` — argument parsing, the curses animation loop,
  and friendly error messages. No logic lives here.

## Limitations, honestly

- It is ASCII. The PNG export is a pixel-art cousin of the frame, not a
  photograph of your terminal.
- Trees are one design (`\*/` pines). Broadleaf trees would be nice;
  not there yet.
- Very small terminals clip the frame instead of scaling it. Use
  `--width`/`--height` to fit.
- The animation uses curses, so no colour in the terminal yet — the
  exports carry the colour. Colour in-terminal is the next thing I
  want to add.

## Tests

```bash
pip install pytest
python -m pytest
```

18 tests: seed determinism, every preset rendering, rain motion, PNG
structure, overwrite protection, CLI exit codes.

## License

MIT — see [LICENSE](LICENSE).

Made by [Krrish](https://github.com/codewithkrrish) ·
[@espreesio](https://www.instagram.com/espreesio) on Instagram.
If a seed grows something you like, I would genuinely enjoy seeing it.
