# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Write a measured profile as a table (CSV) or as a solid to subtract from your own part (OpenSCAD, STL)."""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


def outline(profile, tolerance=0.05):
    """Simplified (x, diameter) points, as few as `tolerance` (mm) allows.

    Dips that are short (under 16 mm) and shallow (under 0.35 mm) are filled: they come from printed text.
    A tip too thin to be measured gets the diameter of the first section that was measured.
    """
    good = np.isfinite(profile.diameter)
    x, d = profile.x[good], ndi.median_filter(profile.diameter[good], size=13, mode="nearest")
    filled = ndi.grey_closing(d, size=min(65, len(d)), mode="nearest")
    d = np.where(filled - d < 0.35, filled, d)
    x = np.r_[min(0.0, x[0]), x, max(profile.length, x[-1] + 0.01)]
    d = np.r_[d[0], d, d[-1]]
    keep, stack = {0, len(x) - 1}, [(0, len(x) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        gap = abs(d[a : b + 1] - np.interp(x[a : b + 1], [x[a], x[b]], [d[a], d[b]]))
        k = int(gap.argmax())
        if gap[k] > tolerance:
            keep.add(a + k)
            stack += [(a, a + k), (a + k, b)]
    index = sorted(keep)
    return np.c_[x[index], d[index]]


def write_csv(profile, path):
    table = np.c_[profile.x, profile.diameter, profile.seen, profile.axis_height, profile.sharpness]
    header = "distance_mm,diameter_mm,seen_width_mm,axis_height_mm,edge_sharpness"
    np.savetxt(path, table, fmt="%.3f", delimiter=",", header=header, comments="")


def write_scad(profile, path, name="part"):
    """OpenSCAD module: `difference() { my_holder(); part(clearance = 0.2); }`. The thin end is at z = 0."""
    points = ", ".join(f"[{x:.2f}, {d:.2f}]" for x, d in outline(profile))
    facets = 6 if profile.section == "hex" else 128
    with open(path, "w") as f:
        f.write(
            f"// Measured with gridcaliper. [distance from the thin end, diameter] in mm\n"
            f"{name}_profile = [{points}];\n\n"
            f"// clearance: added to every diameter\n"
            f"module {name}(clearance = 0) {{\n"
            f"  p = {name}_profile;\n"
            f"  rotate_extrude($fn = {facets})\n"
            f"    polygon(concat([[0, p[0][0]]], [for (q = p) [(q[1] + clearance) / 2, q[0]]], "
            f"[[0, p[len(p) - 1][0]]]));\n"
            f"}}\n\n"
            f"{name}();\n"
        )


def solid(profile, clearance=0.0):
    """Closed triangle mesh of the object, (n, 3, 3) in mm. The thin end is at z = 0."""
    points = outline(profile)
    facets = 6 if profile.section == "hex" else 96
    angle = np.arange(facets) * 2 * np.pi / facets
    circle = np.c_[np.cos(angle), np.sin(angle)]
    rings = [np.c_[circle * (d + clearance) / 2, np.full(facets, x)] for x, d in points]
    triangles = []
    following = np.roll(np.arange(facets), -1)
    for low, high in zip(rings, rings[1:]):
        triangles += [np.stack([low, low[following], high[following]], 1), np.stack([low, high[following], high], 1)]
    for ring, order in ((rings[0], -1), (rings[-1], 1)):
        centre = np.broadcast_to([0, 0, ring[0, 2]], ring.shape)
        cap = np.stack([centre, ring, ring[following]], 1)
        triangles.append(cap[:, ::order] if order < 0 else cap)
    return np.concatenate(triangles)


def write_stl(profile, path, clearance=0.0):
    triangles = solid(profile, clearance)
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True) + 1e-12
    record = np.zeros(len(triangles), np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]))
    record["n"], record["v"] = normals, triangles.reshape(-1, 9)
    with open(path, "wb") as f:
        f.write(b"gridcaliper".ljust(80, b" ") + np.uint32(len(triangles)).tobytes() + record.tobytes())
