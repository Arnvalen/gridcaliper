# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Pictures to check a measurement by eye."""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .photo import principal_axis

INK, SOFT, RULE, BLUE, RED = (30, 30, 30), (100, 100, 100), (222, 222, 222), (24, 95, 165), (210, 30, 30)


def _font(size):
    return ImageFont.load_default(size)


def _to_image(array):
    return Image.fromarray((np.nan_to_num(array, nan=1).clip(0, 1) * 255).astype(np.uint8))


def flat_view(photo, path, zoom=None):
    """The photo seen from above, with a ruler in mm. Returns the rough objects found (not with `zoom`)."""
    low, high = zoom if zoom else (photo.low - 6, photo.high + 6)
    size = float(np.max(np.asarray(high, float) - np.asarray(low, float)))
    scale = min(max(3.0, 1500 / size), max(4.0, photo.px_per_mm))
    array, corner = photo.flatten(scale, low=low, high=high)
    picture = _to_image(array)
    left, top = 64, 36
    sheet = Image.new("RGB", (picture.width + left, picture.height + top), "white")
    sheet.paste(picture, (left, top))
    draw = ImageDraw.Draw(sheet)
    step = 2 if size < 25 else 5 if size < 72 else 10 if size < 172 else 20
    for v in np.arange(np.ceil(corner[0] / step) * step, corner[0] + picture.width / scale, step):
        x = left + (v - corner[0]) * scale
        draw.line([(x, top - 8), (x, top + 6)], fill=RED, width=2)
        draw.text((x, top - 32), f"{v:.0f}", fill=RED, font=_font(20), anchor="ma")
    for v in np.arange(np.ceil(corner[1] / step) * step, corner[1] + picture.height / scale, step):
        y = top + (v - corner[1]) * scale
        draw.line([(left - 8, y), (left + 6, y)], fill=RED, width=2)
        draw.text((left - 12, y), f"{v:.0f}", fill=RED, font=_font(20), anchor="rm")
    found = []
    if not zoom:
        for i, region in enumerate(photo.objects()[:12]):
            centre, u, n = principal_axis(region)
            s, t = (region - centre) @ u, (region - centre) @ n
            corners = [(s.min(), t.min()), (s.max(), t.min()), (s.max(), t.max()), (s.min(), t.max())]
            box = [(centre + a * u + b * n - corner) * scale + [left, top] for a, b in corners]
            draw.polygon([tuple(p) for p in box], outline=(0, 0, 230))
            draw.text(tuple(box[0]), str(i), fill=(0, 0, 230), font=_font(26))
            found.append((centre, float(np.ptp(s)), float(np.ptp(t))))
    sheet.save(path)
    return found


def round_report(profile, path, title="", marks=()):
    """Straightened object with the contour found, above the diameter along the axis.

    marks: (start, end, label) zones to highlight.
    """
    view, photo = profile.view, profile.view["photo"]
    span = max(15.0, profile.length)
    k = float(np.clip(1450 / (span + 12), 6, 40))
    half = max(8.0, float(np.nanmax(profile.seen)) / 2 + 5)
    left, top, strip = 100, 110, int(2 * half * k)
    base = top + strip + 420
    sheet = Image.new("RGB", (int((span + 12) * k) + 140, base + 90), "white")
    draw = ImageDraw.Draw(sheet)

    def px(x):
        return left + (x + 6) * k

    s, t = np.arange(-6, span + 6, 1 / k), np.arange(-half, half, 1 / k)
    where = view["centre"] + (view["origin"] + s)[None, :, None] * view["u"] + t[:, None, None] * view["n"]
    sheet.paste(_to_image(photo.sample(where, max(0, photo.px_per_mm / k / 2.5))), (left, top))
    middle = top + half * k
    for side in (0, 1):
        line = [(px(a - view["origin"]), middle + b * k) for a, b in zip(view["along"], view["edges"][:, side])]
        draw.line(line, fill=(0, 200, 255), width=2)
    draw.line([(px(0), top - 4), (px(0), top + strip)], fill=RED, width=2)
    draw.text((left, 14), title, fill=INK, font=_font(30))
    note = "Blue: contour found. Red: origin of the distances. Check both before you use the numbers."
    draw.text((left, 60), note, fill=SOFT, font=_font(21))

    biggest = max(4.0, float(np.nanmax(profile.diameter)) * 1.25)
    tick = 1 if biggest < 7 else 2 if biggest < 16 else 5
    chart_top = top + strip + 110

    def py(v):
        return base - (base - chart_top) * v / biggest

    for start, end, label in marks:
        draw.rectangle([px(start), chart_top, px(end), base], fill=(228, 238, 248))
        for x in (start, end):
            x = px(view["on_paper"](x))
            draw.line([(x, top), (x, top + strip)], fill=INK)
        draw.text((px((start + end) / 2), top + strip + 34), label, fill=INK, font=_font(23), anchor="md")
    for v in np.arange(0, biggest, tick):
        draw.line([(px(0), py(v)), (px(span), py(v))], fill=RULE)
        draw.text((px(0) - 14, py(v)), f"{v:.0f}", fill=SOFT, font=_font(20), anchor="rm")
    for v in np.arange(0, span + 0.1, 10 if span > 60 else 5 if span > 25 else 2):
        draw.line([(px(v), base), (px(v), base + 6)], fill=SOFT)
        draw.text((px(v), base + 10), f"{v:.0f}", fill=SOFT, font=_font(20), anchor="ma")
    curve = [(px(a), py(b)) for a, b in zip(profile.x, profile.diameter) if np.isfinite(b)]
    draw.line(curve, fill=BLUE, width=3)
    what = "Corner-to-corner width" if profile.section == "hex" else "Diameter"
    draw.text((px(0), chart_top - 42), f"{what} (mm) against the distance from the origin", fill=INK, font=_font(23))
    draw.text((px(span), base + 42), "distance (mm)", fill=SOFT, font=_font(20), anchor="ra")
    sheet.save(path)
