import struct

import pytest

from driftgrove.cli import main
from driftgrove.export import ExportError, atomic_write, frame_to_html, frame_to_png
from driftgrove.landscape import PRESETS, Scene, seed_to_int


def make(seed="monsoon-42", preset="meadow", w=64, h=20):
    return Scene(seed=seed, preset=PRESETS[preset], width=w, height=h)


def test_same_seed_same_frame():
    assert make().render(5, "day", 1) == make().render(5, "day", 1)


def test_different_seed_different_frame():
    assert make("alpha").render() != make("beta").render()


def test_frame_dimensions():
    frame = make(w=50, h=16).render()
    assert len(frame) == 16
    assert all(len(row) == 50 for row in frame)


def test_every_preset_renders():
    for name in PRESETS:
        frame = make(preset=name).render()
        assert any("^" in row or "|" in row for row in frame), name


def test_night_has_stars_and_moon():
    frame = make(preset="nightgrove").render(phase="night", rain=0)
    text = "\n".join(frame)
    assert "*" in text and "C" in text


def test_rain_adds_streaks_and_moves():
    scene = make()
    dry = "\n".join(scene.render(3, "day", 0))
    wet_a = scene.render(3, "day", 3)
    wet_b = scene.render(4, "day", 3)
    assert "\n".join(wet_a).count("/") > dry.count("/")
    assert wet_a != wet_b


def test_bad_phase_and_rain_rejected():
    with pytest.raises(ValueError):
        make().render(phase="midnight")
    with pytest.raises(ValueError):
        make().render(rain=9)


def test_too_small_scene_rejected():
    with pytest.raises(ValueError):
        make(w=10, h=20)


def test_seed_hash_is_stable_and_spread():
    assert seed_to_int("grove") == seed_to_int("grove")
    assert seed_to_int("grove") != seed_to_int("grove2")


def test_html_export_escapes_seed():
    page = frame_to_html(make().render(), "<script>", "meadow", "day")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "driftgrove" in page


def test_png_export_is_a_real_png():
    data = frame_to_png(make(w=40, h=12).render(), "dusk")
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (40 * 7, 12 * 11)


def test_png_empty_frame_rejected():
    with pytest.raises(ExportError):
        frame_to_png([], "day")


def test_atomic_write_refuses_clobber(tmp_path):
    target = tmp_path / "frame.html"
    atomic_write(target, b"one")
    with pytest.raises(ExportError):
        atomic_write(target, b"two")
    assert target.read_bytes() == b"one"
    atomic_write(target, b"two", force=True)
    assert target.read_bytes() == b"two"


def test_cli_once_prints_frame_and_seed(capsys):
    assert main(["--seed", "testgrove", "--once", "--width", "48",
                 "--height", "14"]) == 0
    out = capsys.readouterr().out
    assert "seed testgrove" in out
    assert len(out.strip().splitlines()) == 15


def test_cli_bad_rain_is_usage_error(capsys):
    assert main(["--rain", "7", "--once"]) == 2
    assert "Traceback" not in capsys.readouterr().err


def test_cli_export_dry_run_writes_nothing(tmp_path, capsys):
    target = tmp_path / "grove.png"
    assert main(["--seed", "x", "--export-png", str(target),
                 "--dry-run"]) == 0
    assert not target.exists()
    assert "dry run" in capsys.readouterr().out


def test_cli_export_then_refuse_overwrite(tmp_path, capsys):
    target = tmp_path / "grove.html"
    assert main(["--seed", "x", "--export-html", str(target)]) == 0
    assert target.exists()
    assert main(["--seed", "x", "--export-html", str(target)]) == 1
    assert "already exists" in capsys.readouterr().err


def test_cli_list_presets(capsys):
    assert main(["--list-presets"]) == 0
    out = capsys.readouterr().out
    for name in PRESETS:
        assert name in out
