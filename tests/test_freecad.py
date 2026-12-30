import re
import shutil
import subprocess
import zipfile

import numpy as np
import pytest

from gridcaliper.export import outline
from gridcaliper.freecad import run_freecad, write_freecad
from gridcaliper.round import RoundProfile


def tapered(section):
    x = np.arange(0, 60, 0.25)
    d = np.interp(x, [0, 10, 60], [4.0, 9.0, 8.0])
    ones = np.ones_like(x)
    return RoundProfile(x, d, d, 4 * ones, ones, 60.0, section, False)


def freecad_is_here():
    if shutil.which("freecadcmd") or shutil.which("FreeCADCmd"):
        return True
    flatpak = shutil.which("flatpak")
    return (
        bool(flatpak) and subprocess.run([flatpak, "info", "org.freecad.FreeCAD"], capture_output=True).returncode == 0
    )


@pytest.mark.parametrize("section", ["round", "hex"])
def test_macro_holds_the_profile(section, tmp_path):
    profile = tapered(section)
    write_freecad(profile, tmp_path / "it's a pen.FCMacro", clearance=0.2)
    text = (tmp_path / "it's a pen.FCMacro").read_text(encoding="utf-8")
    compile(text, "macro", "exec")
    points = [[float(v) for v in pair] for pair in re.findall(r"^    \((\S+), (\S+)\),$", text, re.M)]
    assert np.allclose(points, outline(profile), atol=0.006)
    assert "CLEARANCE = 0.200" in text
    assert ("Part::Loft" in text) == (section == "hex")


@pytest.mark.skipif(not freecad_is_here(), reason="FreeCAD is not installed")
@pytest.mark.parametrize("section", ["round", "hex"])
def test_document_made_by_freecad(section, tmp_path):
    write_freecad(tapered(section), tmp_path / "pen.FCMacro")
    document = run_freecad(tmp_path / "pen.FCMacro")
    assert document == (tmp_path / "pen.FCStd").resolve()
    names = zipfile.ZipFile(document).namelist()
    assert "Document.xml" in names and any(name.startswith("Body") for name in names)
