import pytest

from gridcaliper.cli import main


def test_round(bar, tmp_path, capsys):
    main(
        ["round", str(bar), "--section", "hex", "--at", "60", "--out", str(tmp_path), "--export", "csv", "scad", "stl"]
    )
    out = capsys.readouterr().out
    assert "diameter at 60 mm: 8.3" in out
    assert "assumes a hex section" in out
    assert {p.name for p in tmp_path.iterdir()} == {"bar_round.png", "bar.csv", "bar.scad", "bar.stl"}


def test_view_and_negative_points(card, tmp_path, capsys):
    main(["view", str(card), "--out", str(tmp_path), "--zoom", "-20,-20:20,20"])
    main(["caliper", str(card), "-20,-10", "20,10", "--out", str(tmp_path)])
    assert " mm (spread" in capsys.readouterr().out


def test_clear_error(tmp_path):
    with pytest.raises(SystemExit, match="error"):
        main(["view", str(tmp_path / "missing.jpg")])
    (tmp_path / "photo.heic").write_bytes(b"not an image that Pillow knows")
    with pytest.raises(SystemExit, match="JPEG"):
        main(["view", str(tmp_path / "photo.heic")])
