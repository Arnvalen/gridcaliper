# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Write a measured profile as an editable FreeCAD document, through a macro that FreeCAD runs."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .export import outline

HEAD = """\
# Measured with gridcaliper. In FreeCAD: Macro > Macros, choose this file, Execute. Or: freecadcmd {name}.FCMacro
# The result is an editable document, saved next to this file. The thin end is at z = 0.
# In the table "Dimensions", change the clearance (added to every diameter) or any diameter.
import os

import FreeCAD as App
import Part

NAME = {name!r}
CLEARANCE = {clearance:.3f}
PROFILE = [  # distance from the thin end, diameter, in mm
{profile}
]

doc = App.newDocument(NAME)
sheet = doc.addObject("Spreadsheet::Sheet", "Dimensions")
sheet.set("A1", "clearance (added to every diameter)")
sheet.set("B1", f"={{CLEARANCE}} mm")
sheet.setAlias("B1", "clearance")
sheet.set("A3", "distance from the thin end")
sheet.set("B3", "{what}")
for i, (z, d) in enumerate(PROFILE):
    for column, alias, value in (("A", "z", z), ("B", "d", d)):
        sheet.set(f"{{column}}{{i + 4}}", f"={{value}} mm")
        sheet.setAlias(f"{{column}}{{i + 4}}", f"{{alias}}{{i}}")
sheet.setColumnWidth("A", 260)
sheet.setColumnWidth("B", 200)
doc.recompute()
"""

ROUND = """
import Sketcher

# half of the section, turned around the z axis; the points of the sketch follow the table
sketch = doc.addObject("Sketcher::SketchObject", "Outline")
sketch.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(1, 0, 0), 90))
points = [(0, PROFILE[0][0])] + [(d / 2, z) for z, d in PROFILE] + [(0, PROFILE[-1][0])]
corners = [App.Vector(x, y, 0) for x, y in points]
sketch.addGeometry([Part.LineSegment(a, b) for a, b in zip(corners, corners[1:] + corners[:1])], False)
last = len(corners) - 1
sketch.addConstraint([Sketcher.Constraint("Coincident", i, 2, (i + 1) % (last + 1), 1) for i in range(last + 1)])
for i in (0, last):
    sketch.addConstraint(Sketcher.Constraint("PointOnObject", i, 1, -2))
    sketch.addConstraint(Sketcher.Constraint("Horizontal", 0 if i == 0 else last - 1))
for i, (z, d) in enumerate(PROFILE):
    across = sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, i + 1, 1, d / 2))
    sketch.setExpression(f"Constraints[{across}]", f"(<<Dimensions>>.d{i} + <<Dimensions>>.clearance) / 2")
    along = sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, i + 1, 1, z))
    sketch.setExpression(f"Constraints[{along}]", f"<<Dimensions>>.z{i}")

body = doc.addObject("Part::Revolution", "Body")
body.Source, body.Axis, body.Base, body.Angle, body.Solid = sketch, (0, 0, 1), (0, 0, 0), 360, True
hidden = [sketch]
"""

HEX = """
# one hexagon per line of the table, joined by flat faces
hidden = []
for i, (z, d) in enumerate(PROFILE):
    section = doc.addObject("Part::RegularPolygon", f"Section{i}")
    section.Polygon, section.Circumradius, section.Placement.Base.z = 6, d / 2, z
    section.setExpression("Circumradius", f"(<<Dimensions>>.d{i} + <<Dimensions>>.clearance) / 2")
    section.setExpression("Placement.Base.z", f"<<Dimensions>>.z{i}")
    hidden.append(section)
body = doc.addObject("Part::Loft", "Body")
body.Sections, body.Solid, body.Ruled = hidden, True, True
"""

TAIL = """
body.Label = NAME
doc.recompute()
for item in hidden:
    item.Visibility = False
doc.saveAs(os.path.join(os.path.dirname(os.path.abspath(__file__)), NAME + ".FCStd"))
print(f"{NAME}: valid {body.Shape.isValid()}, volume {body.Shape.Volume:.1f} mm3")
"""


def write_freecad(profile, path, clearance=0.0):
    """FreeCAD macro that draws the object as an editable document: a table of dimensions drives the solid."""
    path = Path(path)
    hexagonal = profile.section == "hex"
    head = HEAD.format(
        name=path.stem,
        clearance=clearance,
        profile="\n".join(f"    ({x:.2f}, {d:.2f})," for x, d in outline(profile)),
        what="corner to corner" if hexagonal else "diameter",
    )
    path.write_text(head + (HEX if hexagonal else ROUND) + TAIL, encoding="utf-8")


def run_freecad(macro):
    """Run a macro with the FreeCAD of this computer. Returns the document it saved, or None without FreeCAD."""
    macro = Path(macro).resolve()
    document = macro.with_suffix(".FCStd")
    flatpak = ["flatpak", "run", "--command=FreeCADCmd", f"--filesystem={macro.parent}", "org.freecad.FreeCAD"]
    commands = [[name] for name in ("freecadcmd", "FreeCADCmd", "freecad.cmd")] + [flatpak]
    before = document.stat().st_mtime_ns if document.exists() else None
    for command in commands:
        if shutil.which(command[0]):
            try:
                subprocess.run([*command, str(macro)], stdin=subprocess.DEVNULL, capture_output=True, timeout=90)
            except subprocess.TimeoutExpired:
                continue
            if document.exists() and document.stat().st_mtime_ns != before:
                return document
    return None
