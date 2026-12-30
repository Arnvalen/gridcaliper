# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Diameter along a round object (or a hexagonal bar) lying on the paper.

The visible width of a round object is wrong twice: its edges are above the paper, so it looks too large, and
the error depends on its own radius. The shape solves the problem: width gives radius, radius gives the height
of the axis, height corrects the width. A few rounds are enough. A tapered object lies at an angle; its axis
follows the line that rests on two contact points.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from .errors import MeasurementError
from .photo import principal_axis

STEP_ALONG, STEP_ACROSS = 0.25, 0.04  # mm
HEX_FLAT = np.cos(np.pi / 6)  # flat-to-flat over corner-to-corner


@dataclass
class RoundProfile:
    """Diameter (mm) against the distance to the thin end (mm)."""

    x: np.ndarray
    diameter: np.ndarray
    seen: np.ndarray  # width before the height correction
    axis_height: np.ndarray
    sharpness: np.ndarray  # below 0.25, the edge is doubtful
    length: float
    section: str
    touches_border: bool
    view: dict = field(repr=False, default_factory=dict)  # geometry on the paper, for the report

    def at(self, position, window=6.0):
        """Diameter around a position: 80th percentile, so that printed text near an edge does not count."""
        near = (abs(self.x - position) <= window / 2) & np.isfinite(self.diameter)
        return float(np.percentile(self.diameter[near], 80)) if near.any() else float("nan")

    def between(self, start, end):
        """Useful diameter and variation over a zone, for example the seat of a ring."""
        zone = (self.x >= start) & (self.x <= end) & np.isfinite(self.diameter)
        if zone.sum() < 0.6 * (end - start) / STEP_ALONG:
            return float("nan"), float("nan")
        local = [zone & (self.x >= s) & (self.x <= s + 4) for s in np.arange(start, max(start + 1, end - 3), 2)]
        medians = [np.median(self.diameter[k]) for k in local if k.sum() > 4]
        return float(np.percentile(self.diameter[zone], 80)), float(np.ptp(medians)) if medians else 0.0


def _best_path(score, jump=2.5, slope=0.12):
    """Best continuous edge: one column per row. Small moves are cheap, jumps (a collar) cost `jump`."""
    rows, cols = score.shape
    total = score[0].copy()
    came_from = np.zeros((rows, cols), int)
    here = np.arange(cols)
    for i in range(1, rows):
        best, source = total.copy(), here.copy()
        for d in (-2, -1, 1, 2):
            moved = np.full(cols, -1e9)
            moved[max(0, -d) : cols - max(0, d)] = total[max(0, d) : cols - max(0, -d)] - slope * abs(d)
            better = moved > best
            best[better], source[better] = moved[better], here[better] + d
        top = int(total.argmax())
        better = total[top] - jump > best
        best[better], source[better] = total[top] - jump, top
        total = best + score[i]
        came_from[i] = source
    path = np.zeros(rows, int)
    path[-1] = total.argmax()
    for i in range(rows - 1, 0, -1):
        path[i - 1] = came_from[i, path[i]]
    return path


def resting_axis(position, radius):
    """Slope and offset of the axis height of a body lying on the paper.

    It touches at two points, one on each side of its centre of gravity: an edge of the upper hull of the radius.
    """
    hull = []
    for point in zip(position, radius):
        while len(hull) > 1:
            (x0, y0), (x1, y1) = hull[-2:]
            if (x1 - x0) * (point[1] - y0) < (y1 - y0) * (point[0] - x0):
                break
            hull.pop()
        hull.append(point)
    gravity = float((position * radius**2).sum() / (radius**2).sum())
    i = next((k for k in range(1, len(hull)) if hull[k][0] >= gravity), len(hull) - 1)
    (x0, y0), (x1, y1) = hull[i - 1], hull[i]
    slope = (y1 - y0) / (x1 - x0)
    return slope, y0 - slope * x0


def _gradient(image, sigma):
    return np.sqrt(
        sum(ndi.gaussian_filter1d(image[..., c], sigma / STEP_ACROSS, axis=1, order=1) ** 2 for c in range(3))
    )


def _edges(photo, points, centre, u, n):
    """Left and right edges of the object, every STEP_ALONG mm along the axis."""
    s = (points - centre) @ u
    along = np.arange(s.min() - 16, s.max() + 3, STEP_ALONG)
    half = max(15.0, float(np.ptp((points - centre) @ n)) / 2 + 10)
    across = np.arange(-half, half + STEP_ACROSS / 2, STEP_ACROSS)
    middle = len(across) // 2
    where = centre + along[:, None, None] * u + across[None, :, None] * n
    image = photo.sample(where, max(0.6, photo.px_per_mm * 0.03))
    outside = ndi.binary_dilation(np.isnan(image).any(-1), iterations=5)
    image = np.nan_to_num(image, nan=0.8)
    light = image.mean(-1)
    paper = ndi.gaussian_filter1d(np.percentile(light, 85, axis=1), 2 / STEP_ALONG)[:, None]

    # Sharp edges only: the edge of a shadow is soft, so it is as strong at a coarse scale as at a fine one.
    relative = np.log(ndi.gaussian_filter1d(image, 0.35 / STEP_ALONG, axis=0) / paper[..., None] + 0.06)
    sharp = np.maximum(_gradient(relative, 0.09) - _gradient(relative, 0.45), 0) / STEP_ACROSS
    sharp[outside] = 0
    linear = _gradient(ndi.gaussian_filter1d(image**2.2, 0.35 / STEP_ALONG, axis=0), 0.08)  # exact position

    # Surely the object: a strong hue (a tinted shadow stays below 0.25) or black.
    hue = image / (image.sum(-1, keepdims=True) + 1e-3)
    paper_hue = np.median(hue[:, abs(across) > half - 6].reshape(-1, 3), 0)
    certain = (abs(hue - paper_hue).sum(-1) > 0.3) & (light > 0.05) | (light < 0.09 * paper)
    certain = ndi.binary_opening(certain, np.ones((3, int(0.2 / STEP_ACROSS))))

    inside = np.flatnonzero((along >= s.min() + 0.3) & (along <= s.max() - 0.3))
    rows = np.arange(len(inside))
    edges, sharpness = np.full((len(along), 2), np.nan), np.zeros((len(along), 2))
    full = 0.45 * np.median(sharp[inside].max(1))
    window, gap, reach = int(0.75 / STEP_ACROSS), int(0.15 / STEP_ACROSS), int(0.3 / STEP_ACROSS)
    for side, half_plane in enumerate((slice(middle, None, -1), slice(middle, None))):
        g, solid, f = sharp[inside][:, half_plane], certain[inside][:, half_plane], linear[inside][:, half_plane]
        cols = g.shape[1]
        score = np.minimum(g / full, 1)
        solid_outside = np.minimum((np.cumsum(solid[:, ::-1], 1)[:, ::-1] - solid) * STEP_ACROSS, 3)
        padded = np.pad(score, ((0, 0), (0, window + gap)))[:, gap:]
        edge_outside = ndi.maximum_filter1d(padded, window, axis=1, origin=-(window // 2))[:, :cols]
        # Another sharp edge just outside is the real one: text is often printed close to the edge.
        value = score - 0.4 * edge_outside - 1.5 * solid_outside + 0.008 * STEP_ACROSS * np.arange(cols)
        path = _best_path(value).clip(reach + 1, cols - reach - 2)
        sharpness[inside, side] = np.stack([g[rows, path + k] for k in (-1, 0, 1)]).max(0) / full
        weighted = [f[rows, path + k] * np.exp(-((k / reach) ** 2)) for k in range(-reach, reach + 1)]
        path = path + np.stack(weighted).argmax(0) - reach
        before, peak, after = (f[rows, path + k] for k in (-1, 0, 1))
        offset = np.clip((before - after) / (2 * (before - 2 * peak + after) - 1e-12), -0.5, 0.5)
        distance = (path + offset) * STEP_ACROSS + (across[middle] if side else -across[middle])
        edges[inside, side] = distance if side else -distance
    cut = bool(outside[inside][:, abs(across) < 3].any())
    dark = ndi.gaussian_filter1d(light, 0.1 / STEP_ACROSS, axis=1)[:, abs(across) < 0.7].min(1) < 0.40 * paper[:, 0]
    return s, along, edges, sharpness, cut, dark


def measure_round(photo, section="round", axis=None, width=11.0, flip=False, offset=0.0, rank=0):
    """Profile of the largest elongated object of the photo (or the `rank`-th).

    section: "round", or "hex" for a hexagonal bar lying on a flat (diameters are then corner to corner).
    axis: ((x, y), (x, y)) thin end first, in mm on the flattened photo, when the object is not found by itself.
    width: rough width of the object, only used with `axis`.
    flip: measure from the thick end instead. offset: move the origin outwards by this much (mm).
    """
    if section not in ("round", "hex"):
        raise ValueError("section must be 'round' or 'hex'")
    if axis is not None:
        start, end = np.asarray(axis[0], float), np.asarray(axis[1], float)
        length = np.hypot(*(end - start))
        u = (end - start) / length
        n = np.array([-u[1], u[0]])
        centre = (start + end) / 2
        points = np.array(
            [centre + a * u + b * n for a in np.linspace(-length / 2, length / 2, 200) for b in (-width / 2, width / 2)]
        )
    else:
        found = []
        for region in photo.objects():
            c, u, n = principal_axis(region)
            size = np.ptp((region - c) @ u), np.ptp((region - c) @ n)
            if size[0] > 12 and size[0] > 2 * size[1]:
                found.append(region)
        if len(found) <= rank:
            raise MeasurementError(
                "No elongated object found (white, clear or metallic?). Run `gridcaliper view`, read both ends in mm, "
                "then pass --axis x1,y1:x2,y2 with the thin end first."
            )
        points = found[rank]
        centre, u, n = principal_axis(points)
        s, t = (points - centre) @ u, (points - centre) @ n
        first, last = np.ptp(t[s < s.min() + 8]), np.ptp(t[s > s.max() - 8])
        if (first > last) != flip:
            u, n = -u, -n

    for turn in range(4):  # straighten the axis on the edges found
        s, along, edges, sharpness, cut, dark = _edges(photo, points, centre, u, n)
        ok = ~np.isnan(edges).any(1)
        seen, middle = edges[:, 1] - edges[:, 0], edges.mean(1)
        straight = ok & (seen > 0.85 * np.nanpercentile(seen, 80)) & (sharpness.min(1) > 0.3)
        straight = straight if straight.sum() > 20 else ok
        line = np.polyfit(along[straight], middle[straight], 1)
        error = abs(middle - np.polyval(line, along))
        straight &= error < 3 * np.median(error[straight]) + 0.02
        line = np.polyfit(along[straight], middle[straight], 1)
        if turn == 3 or (turn and abs(line[0]) < 2e-4 and abs(line[1]) < 0.01):
            break
        centre = centre + n * line[1]
        u = u + n * line[0]
        u /= np.hypot(*u)
        n = np.array([-u[1], u[0]])

    if axis is not None:
        origin = (start - centre) @ u - offset
    else:  # a thin dark tip (pen nib) is too narrow to be part of the object found
        i = tip = int(np.argmax(ok))
        while i > 0 and (tip - i) * STEP_ALONG < 4:
            i -= 1
            if dark[i] and dark[max(0, i - 1)]:
                tip = i
        origin = along[tip] - offset

    # Width -> radius -> height of the axis -> corrected width, until nothing moves.
    camera_n, camera_u = (photo.camera_position[:2] - centre) @ n, (photo.camera_position[:2] - centre) @ u
    camera_z = photo.camera_position[2]
    along, edges, seen = along[ok], edges[ok], seen[ok]
    diameter, flat = seen, HEX_FLAT if section == "hex" else 1.0
    for _ in range(8):
        radius = ndi.median_filter(diameter, size=int(6 / STEP_ALONG) | 1, mode="nearest") / 2 * flat
        axis_line = resting_axis(along, radius)
        height = np.polyval(axis_line, along)
        left, right = (camera_z * edges[:, k] + (camera_n - edges[:, k]) * height for k in (0, 1))
        if section == "hex":  # the visible corners are at the height of the axis
            diameter = (right - left) / camera_z
        else:  # circle tangent to both lines of sight
            sight = np.hypot(camera_z, camera_n - edges[:, 0]) + np.hypot(camera_z, camera_n - edges[:, 1])
            diameter = 2 * (right - left) / sight

    def true(position):
        return position + (camera_u - position) * np.polyval(axis_line, position) / camera_z

    ruler = np.arange(along.min() - 40, along.max() + 40, 0.5)
    return RoundProfile(
        x=true(along) - true(origin),
        diameter=diameter,
        seen=seen,
        axis_height=height,
        sharpness=sharpness[ok].min(1),
        length=float(true(max(along.max(), s.max())) - true(origin)),
        section=section,
        touches_border=cut,
        view=dict(
            photo=photo,
            centre=centre,
            u=u,
            n=n,
            origin=origin,
            along=along,
            edges=edges,
            on_paper=lambda x: float(np.interp(x + true(origin), true(ruler), ruler)) - origin,
        ),
    )


def combine(profiles):
    """Merge several photos of the same object. Returns the profile and the typical difference between photos.

    Under 0.25 mm of difference the diameters are averaged. Above, the body is not round (or badly placed) and
    the largest one is kept: take one photo, then turn the object by 90 degrees around its axis and take another.
    """
    if len(profiles) == 1:
        return profiles[0], 0.0
    x = np.arange(0, max(p.length for p in profiles), STEP_ALONG)

    def on_common(values, p):
        return np.interp(x, p.x, np.where(p.sharpness > 0.25, values, np.nan), left=np.nan, right=np.nan)

    stack = np.array([on_common(p.diameter, p) for p in profiles])
    common = ~np.isnan(stack).any(0) & (x > 0.2 * x[-1])
    difference = float(np.median(np.ptp(stack[:, common], axis=0))) if common.any() else 0.0
    known = ~np.isnan(stack).all(0)
    merge = np.nanmax if difference > 0.25 else np.nanmean
    first = profiles[0]

    def merged(name, how):
        values = np.array([on_common(getattr(p, name), p) for p in profiles])[:, known]
        return how(values, axis=0)

    result = RoundProfile(
        x=x[known],
        diameter=merged("diameter", merge),
        seen=merged("seen", np.nanmean),
        axis_height=merged("axis_height", np.nanmean),
        sharpness=merged("sharpness", np.nanmin),
        length=float(np.median([p.length for p in profiles])),
        section=first.section,
        touches_border=any(p.touches_border for p in profiles),
        view=first.view,
    )
    return result, difference
