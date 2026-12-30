# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Command line: gridcaliper view | caliper | round."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np

from . import __version__
from .caliper import caliper
from .errors import MeasurementError
from .export import write_csv, write_scad, write_stl
from .freecad import run_freecad, write_freecad
from .photo import Photo
from .report import flat_view, round_report
from .round import combine, measure_round


def _point(text):
    try:
        x, y = (float(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError(f"expected x,y in mm, got {text!r}") from None
    return x, y


def _pair(text):
    parts = text.split(":")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError(f"expected x1,y1:x2,y2 in mm, got {text!r}")
    return _point(parts[0]), _point(parts[1])


def _parser():
    parser = argparse.ArgumentParser(
        prog="gridcaliper", description="Measure small objects from a photo taken on graph paper."
    )
    parser.add_argument("--version", action="version", version=__version__)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--pitch", type=float, default=4.0, help="size of one square in mm (default: 4)")
    common.add_argument("--out", type=Path, default=Path("."), help="folder for the results")
    common.add_argument("--name", help="base name of the results (default: name of the photo)")
    commands = parser.add_subparsers(dest="command", required=True)

    view = commands.add_parser("view", parents=[common], help="flatten the photo and draw a ruler in mm on it")
    view.add_argument("photo", type=Path)
    view.add_argument("--zoom", type=_pair, metavar="X0,Y0:X1,Y1", help="only this part of the paper, in mm")

    two = commands.add_parser("caliper", parents=[common], help="distance between two edges")
    two.add_argument("photo", type=Path)
    two.add_argument("points", type=_point, nargs="+", metavar="X,Y", help="pairs of rough points, read on the view")
    two.add_argument("--height", type=float, default=0.0, help="height of the edges above the paper, in mm")

    turned = commands.add_parser("round", parents=[common], help="diameter all along a round or hexagonal object")
    turned.add_argument("photos", type=Path, nargs="+", help="one photo, or several of the same object")
    turned.add_argument("--section", choices=("round", "hex"), default="round")
    turned.add_argument("--at", type=float, nargs="+", default=[], metavar="MM", help="print the diameter there")
    turned.add_argument("--axis", type=_pair, action="append", metavar="X1,Y1:X2,Y2", help="both ends, thin end first")
    turned.add_argument("--width", type=float, default=11.0, help="rough width in mm, with --axis")
    turned.add_argument("--flip", action="store_true", help="count the distances from the thick end")
    turned.add_argument("--offset", type=float, default=0.0, help="move the origin outwards by this much, in mm")
    turned.add_argument("--rank", type=int, default=0, help="0 for the largest object, 1 for the next one...")
    turned.add_argument("--export", nargs="+", choices=("csv", "scad", "freecad", "stl"), default=[])
    turned.add_argument("--clearance", type=float, default=0.0, help="added to the diameters, in mm (STL, FreeCAD)")
    return parser


def _open(path, pitch):
    photo = Photo(path, pitch)
    print(f"{path.name}: {photo.summary()}")
    for warning in photo.warnings():
        print(f"warning: {warning}")
    return photo


def _view(args, base):
    photo = _open(args.photo, args.pitch)
    target = f"{base}_view.png"
    for i, (centre, length, width) in enumerate(flat_view(photo, target, args.zoom)):
        print(f"object {i}: about {length:.1f} x {width:.1f} mm at {centre[0]:.0f},{centre[1]:.0f} (rough)")
    print(f"wrote {target}")


def _caliper(args, base):
    if len(args.points) % 2:
        raise MeasurementError("Points go in pairs: x1,y1 x2,y2")
    photo = _open(args.photo, args.pitch)
    for first, second in zip(args.points[::2], args.points[1::2]):
        distance, spread, (a, b) = caliper(photo, first, second, args.height)
        note = "" if args.height else ", edges assumed to touch the paper"
        print(f"{a[0]:.2f},{a[1]:.2f} to {b[0]:.2f},{b[1]:.2f}: {distance:.2f} mm (spread {spread:.2f}){note}")


def _round(args, base):
    axes = args.axis or [None]
    profiles = []
    for i, path in enumerate(args.photos):
        axis = axes[min(i, len(axes) - 1)]
        profiles.append(
            measure_round(_open(path, args.pitch), args.section, axis, args.width, args.flip, args.offset, args.rank)
        )
        if profiles[-1].touches_border:
            print("warning: the object touches the border of the photo or of the grid")
        if (profiles[-1].sharpness < 0.25).mean() > 0.15:
            print("warning: blurred or faint edges on part of the object")
        if axis:
            print("warning: axis given by hand; a white object next to its shadow can read up to 0.4 mm too thin")
    print(f"note: assumes a {args.section} section lying on the paper; a flat object would read too small")
    profile, difference = combine(profiles)
    if difference > 0.25:
        print(f"warning: the photos differ by {difference:.2f} mm, so the object is not round; largest value kept")
    print(f"length {profile.length:.1f} mm, largest diameter {np.nanpercentile(profile.diameter, 99):.2f} mm")
    for x in args.at:
        print(f"diameter at {x:g} mm: {profile.at(x):.2f} mm")
    marks = [(x - 3, x + 3, f"{profile.at(x):.1f} mm") for x in args.at]
    round_report(profile, f"{base}_round.png", Path(base).name.replace("_", " "), marks)
    print(f"wrote {base}_round.png")
    for kind in args.export:
        target = f"{base}.{'FCMacro' if kind == 'freecad' else kind}"
        if kind == "csv":
            write_csv(profile, target)
        elif kind == "scad":
            write_scad(profile, target)
        elif kind == "freecad":
            write_freecad(profile, target, args.clearance)
        else:
            write_stl(profile, target, args.clearance)
        print(f"wrote {target}")
        if kind == "freecad":
            document = run_freecad(target)
            print(f"wrote {document}" if document else "FreeCAD not found here: open it and run the .FCMacro file")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    argv = [" " + a if re.match(r"-[\d.]", a) else a for a in argv]  # "-12,5" is a point, not an option
    args = _parser().parse_args(argv)
    first = args.photos[0] if args.command == "round" else args.photo
    args.out.mkdir(parents=True, exist_ok=True)
    base = str(args.out / (args.name or first.stem))
    try:
        {"view": _view, "caliper": _caliper, "round": _round}[args.command](args, base)
    except (MeasurementError, OSError) as error:
        raise SystemExit(f"error: {error}") from None


if __name__ == "__main__":
    main()
