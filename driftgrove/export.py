"""Export a frame as a standalone HTML page or a PNG image.

PNG is written by hand with zlib + struct. Pulling in Pillow just to
save a rectangle grid felt wrong for a zero-dependency toy, and the PNG
format for raw RGB rows is honestly about forty lines.
"""

from __future__ import annotations

import html
import os
import struct
import tempfile
import zlib
from pathlib import Path

# (sky top, sky bottom, ground, accent) per phase, as RGB tuples.
PALETTES: dict[str, tuple[tuple[int, int, int], ...]] = {
    "dawn": ((43, 32, 64), (232, 145, 90), (46, 74, 48), (255, 205, 140)),
    "day": ((86, 156, 214), (196, 228, 245), (74, 128, 66), (255, 214, 64)),
    "dusk": ((38, 28, 74), (214, 110, 84), (40, 62, 44), (255, 170, 110)),
    "night": ((8, 10, 32), (28, 34, 72), (22, 38, 30), (235, 238, 255)),
}

CELL_W, CELL_H = 7, 11


class ExportError(Exception):
    """Raised when an export cannot be written safely."""


def atomic_write(path: Path, data: bytes, force: bool = False) -> None:
    """Write via a temp file in the same folder, then rename over.

    Refuses to clobber an existing file unless ``force`` — losing a
    frame you liked to a re-export is exactly the kind of papercut this
    tool should not have.
    """
    if path.exists() and not force:
        raise ExportError(f"{path} already exists — pass --force to overwrite it")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def frame_to_html(frame: list[str], seed: str, preset: str, phase: str) -> str:
    """A single self-contained page: no scripts, no external assets."""
    sky_top, sky_bottom, ground, accent = PALETTES[phase]

    def rgb(c: tuple[int, int, int]) -> str:
        return f"rgb({c[0]},{c[1]},{c[2]})"

    body = html.escape("\n".join(frame))
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>driftgrove — seed {html.escape(seed)}</title>
<style>
  body {{ margin:0; min-height:100vh; display:grid; place-items:center;
         background:linear-gradient({rgb(sky_top)},{rgb(sky_bottom)});
         font-family:ui-monospace,Menlo,Consolas,monospace; }}
  figure {{ margin:24px; padding:28px 32px; border-radius:14px;
           background:rgba(10,14,12,.72); box-shadow:0 24px 60px rgba(0,0,0,.35); }}
  pre {{ margin:0; color:{rgb(accent)}; font-size:13px; line-height:1.25;
        overflow-x:auto; }}
  figcaption {{ margin-top:16px; color:#cfd8cf; font-size:13px; }}
  figcaption b {{ color:{rgb(accent)}; }}
</style>
</head>
<body>
<figure>
<pre>{body}</pre>
<figcaption>grown with <b>driftgrove</b> · seed <b>{html.escape(seed)}</b>
· preset {html.escape(preset)} · {html.escape(phase)}</figcaption>
</figure>
</body>
</html>
"""


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def frame_to_png(frame: list[str], phase: str) -> bytes:
    """Render the char grid as coloured cells in a valid PNG."""
    if not frame or not frame[0]:
        raise ExportError("cannot export an empty frame")
    sky_top, sky_bottom, ground, accent = PALETTES[phase]
    cols, rows = len(frame[0]), len(frame)
    width, height = cols * CELL_W, rows * CELL_H
    raw = bytearray()
    for py in range(height):
        raw.append(0)  # filter: none
        row = frame[py // CELL_H]
        t = py / max(1, height - 1)
        sky = tuple(int(sky_top[i] + (sky_bottom[i] - sky_top[i]) * t)
                    for i in range(3))
        for px in range(width):
            ch = row[px // CELL_W]
            in_sky = py <= height * 0.45
            if ch == ":":
                colour = tuple(min(255, c + 26) for c in ground)  # far hills, paler
            elif ch in ".,'_":
                colour = ground
            elif ch in "-~":
                colour = (226, 232, 238) if in_sky else ground
            elif ch in "OC+":
                colour = accent
            elif ch == "*":
                colour = accent if in_sky else (34, 84, 44)  # star vs canopy
            elif ch in "^|\\":
                colour = (34, 84, 44)
            elif ch == "/":
                colour = (150, 190, 220) if in_sky else (34, 84, 44)  # rain vs branch
            elif ch == " ":
                colour = sky if in_sky else ground
            else:
                colour = accent
            raw.extend(colour)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", ihdr)
            + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + _png_chunk(b"IEND", b""))
