"""Command line entry point. Thin on purpose: parsing and printing only."""

from __future__ import annotations

import argparse
import random
import string
import sys
from pathlib import Path

from . import __version__
from .export import ExportError, atomic_write, frame_to_html, frame_to_png
from .landscape import MAX_RAIN, PHASES, PRESETS, Scene

EXIT_OK, EXIT_ERROR, EXIT_USAGE = 0, 1, 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="driftgrove",
        description="Grow a procedural ASCII landscape from a seed. "
                    "Same seed, same grove, every time.")
    p.add_argument("--seed", default=None,
                   help="any word or number; share it and friends see your grove "
                        "(default: a random one, printed so you can keep it)")
    p.add_argument("--preset", choices=sorted(PRESETS), default="meadow",
                   help="landscape flavour (default: meadow)")
    p.add_argument("--phase", choices=PHASES, default=None,
                   help="dawn, day, dusk or night (default: the preset's own)")
    p.add_argument("--rain", type=int, default=None, metavar="0-3",
                   help=f"rain intensity 0-{MAX_RAIN} (default: the preset's own)")
    p.add_argument("--width", type=int, default=96, help="frame width in cells")
    p.add_argument("--height", type=int, default=28, help="frame height in cells")
    p.add_argument("--once", action="store_true",
                   help="print a single frame and exit (good for piping)")
    p.add_argument("--tick", type=int, default=0,
                   help="which animation tick to print/export (default: 0)")
    p.add_argument("--export-html", metavar="FILE",
                   help="save the frame as a standalone HTML page")
    p.add_argument("--export-png", metavar="FILE",
                   help="save the frame as a PNG image")
    p.add_argument("--force", action="store_true",
                   help="allow exports to overwrite existing files")
    p.add_argument("--dry-run", action="store_true",
                   help="say what an export would write, write nothing")
    p.add_argument("--list-presets", action="store_true",
                   help="list presets and exit")
    p.add_argument("--version", action="version", version=f"driftgrove {__version__}")
    return p


def _random_seed() -> str:
    return "".join(random.choices(string.ascii_lowercase, k=4)) + "-" + \
        "".join(random.choices(string.digits, k=3))


def _export(path_text: str, data: bytes, force: bool, dry_run: bool) -> None:
    path = Path(path_text)
    if dry_run:
        print(f"dry run: would write {len(data)} bytes to {path}")
        return
    atomic_write(path, data, force=force)
    print(f"wrote {path} ({len(data)} bytes)")


def _animate(scene: Scene, phase: str, rain: int) -> int:
    """Full-screen curses loop. Arrow keys steer weather and time."""
    import curses

    state = {"tick": 0, "phase": phase, "rain": rain, "wind": 0, "paused": False}

    def loop(win: "curses.window") -> None:
        curses.curs_set(0)
        win.timeout(120)
        while True:
            frame = scene.render(state["tick"], state["phase"],
                                 state["rain"], state["wind"])
            win.erase()
            for i, line in enumerate(frame):
                try:
                    win.addstr(i, 0, line)
                except curses.error:
                    pass  # terminal smaller than the frame; clip, don't crash
            footer = (f" seed {scene.seed} · {scene.preset.name} · {state['phase']}"
                       f" · rain {state['rain']} · ←→ wind ↑↓ rain"
                       f" · space pause · d day/night · q quit")
            try:
                win.addstr(len(frame), 0, footer[: scene.width])
            except curses.error:
                pass
            win.refresh()
            key = win.getch()
            if key in (ord("q"), 27):
                return
            elif key == curses.KEY_LEFT:
                state["wind"] = max(-3, state["wind"] - 1)
            elif key == curses.KEY_RIGHT:
                state["wind"] = min(3, state["wind"] + 1)
            elif key == curses.KEY_UP:
                state["rain"] = min(MAX_RAIN, state["rain"] + 1)
            elif key == curses.KEY_DOWN:
                state["rain"] = max(0, state["rain"] - 1)
            elif key == ord(" "):
                state["paused"] = not state["paused"]
            elif key == ord("d"):
                idx = PHASES.index(state["phase"])
                state["phase"] = PHASES[(idx + 1) % len(PHASES)]
            if not state["paused"]:
                state["tick"] += 1

    curses.wrapper(loop)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list_presets:
        for preset in PRESETS.values():
            print(f"{preset.name:<12} {preset.blurb} "
                  f"(phase {preset.default_phase}, rain {preset.default_rain})")
        return EXIT_OK

    if args.rain is not None and not 0 <= args.rain <= MAX_RAIN:
        print(f"driftgrove: --rain must be between 0 and {MAX_RAIN}",
              file=sys.stderr)
        return EXIT_USAGE
    if args.tick < 0:
        print("driftgrove: --tick cannot be negative", file=sys.stderr)
        return EXIT_USAGE

    seed = args.seed or _random_seed()
    preset = PRESETS[args.preset]
    phase = args.phase or preset.default_phase
    rain = preset.default_rain if args.rain is None else args.rain

    try:
        scene = Scene(seed=seed, preset=preset,
                      width=args.width, height=args.height)
        frame = scene.render(args.tick, phase, rain)
        if args.export_html:
            _export(args.export_html,
                    frame_to_html(frame, seed, preset.name, phase).encode(),
                    args.force, args.dry_run)
        if args.export_png:
            _export(args.export_png, frame_to_png(frame, phase),
                    args.force, args.dry_run)
    except (ValueError, ExportError, OSError) as exc:
        print(f"driftgrove: {exc}", file=sys.stderr)
        return EXIT_ERROR

    if args.export_html or args.export_png:
        print(f"seed {seed} · preset {preset.name} · phase {phase}")
        return EXIT_OK
    if args.once or not sys.stdout.isatty():
        print("\n".join(frame))
        print(f"-- seed {seed} · preset {preset.name} · phase {phase} · rain {rain}")
        return EXIT_OK
    try:
        return _animate(scene, phase, rain)
    except Exception as exc:  # curses missing/broken terminal: still show the grove
        print(f"driftgrove: animation unavailable ({exc}); one frame instead:",
              file=sys.stderr)
        print("\n".join(frame))
        return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
