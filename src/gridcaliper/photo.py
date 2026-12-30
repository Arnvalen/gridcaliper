# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""A photo whose every pixel can be read in millimetres on the paper."""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from .grid import fit_camera, load, locate_grid


class Photo:
    """Load a photo and calibrate it on its grid. `pitch` is the size of one square, in mm."""

    def __init__(self, path, pitch=4.0):
        self.path = str(path)
        self.pixels, focal = load(path)
        self.has_focal_length = focal is not None
        index, points = locate_grid(self.pixels)
        self.crossings_found = len(index)
        self.camera, paper, keep = fit_camera(index, points, self.pixels.shape[:2], focal, pitch)
        self.crossings, self.crossings_px = paper[keep], points[keep]
        self.error = np.hypot(*(self.camera.to_paper(self.crossings_px) - self.crossings).T)  # mm, per crossing
        self.camera_position = self.camera.position()
        self.low, self.high = self.crossings.min(0), self.crossings.max(0)
        middle = (self.low + self.high) / 2
        self.px_per_mm = float(np.hypot(*(self.camera.to_photo(middle + [1, 0]) - self.camera.to_photo(middle))))
        self.tilt = float(
            np.degrees(np.arctan2(np.hypot(*(self.camera_position[:2] - middle)), self.camera_position[2]))
        )

    def summary(self):
        return (
            f"{len(self.crossings)} of {self.crossings_found} crossings used, "
            f"median error {np.median(self.error):.2f} mm (95 % below {np.percentile(self.error, 95):.2f}), "
            f"{self.px_per_mm:.0f} px/mm, camera {self.camera_position[2]:.0f} mm above the paper, "
            f"{self.tilt:.0f} degrees off centre"
        )

    def warnings(self):
        checks = (
            (np.median(self.error) > 0.15, "poor grid fit: curved paper or blurred photo"),
            (self.px_per_mm < 9, "taken from too far: aim for at least 9 px/mm"),
            (self.camera_position[2] < 120, "taken from too close: move back to about 25 cm"),
            (self.tilt > 25, "camera too tilted: hold it above the object"),
            (not self.has_focal_length, "no focal length in the file: camera height is less certain, use the original"),
            (len(self.crossings) < 150, "few squares visible"),
        )
        return [text for failed, text in checks if failed]

    def sample(self, paper, blur=0.0):
        """Colour of the photo at points of the paper (mm). NaN outside the photo. `blur` is in pixels."""
        where = self.camera.to_photo(paper)
        height, width = self.pixels.shape[:2]
        low = np.nanmin(where.reshape(-1, 2), 0) - 4 * blur - 3
        high = np.nanmax(where.reshape(-1, 2), 0) + 4 * blur + 4
        x0, y0 = np.clip(low, 0, [width - 2, height - 2]).astype(int)
        x1, y1 = np.clip(high, [x0 + 2, y0 + 2], [width, height]).astype(int)
        crop = self.pixels[y0:y1, x0:x1]
        at = [where[..., 1] - y0, where[..., 0] - x0]
        channels = []
        for c in range(3):
            channel = ndi.gaussian_filter(crop[..., c], blur) if blur else crop[..., c]
            channels.append(ndi.map_coordinates(channel, at, order=1, cval=np.nan))
        return np.stack(channels, -1)

    def flatten(self, scale=5.0, margin=6.0, low=None, high=None):
        """Photo seen exactly from above, `scale` pixels per mm. Returns the image and the paper point of its corner."""
        low = self.low - margin if low is None else np.asarray(low, float)
        high = self.high + margin if high is None else np.asarray(high, float)
        width, height = np.ceil((high - low) * scale).astype(int)
        x = low[0] + (np.arange(width) + 0.5) / scale
        y = low[1] + (np.arange(height) + 0.5) / scale
        return self.sample(np.stack(np.meshgrid(x, y), -1), max(0, self.px_per_mm / scale / 2.5)), low

    def objects(self, scale=5.0, min_area=12.0):
        """Rough regions that are not paper, largest first, as arrays of points in mm.

        Something is an object when its hue differs from the paper, or when it is much darker than a shadow.
        White, clear and grey objects are usually missed.
        """
        image, corner = self.flatten(scale)
        outside = np.isnan(image).any(-1)
        image = np.nan_to_num(image, nan=1.0)
        light = image.sum(-1) + 1e-3
        hue = image / light[..., None]
        step = int(max(1, scale))

        def enlarge(small):
            return ndi.zoom(small, np.array(light.shape) / np.array(small.shape), order=1)

        paper_hue = np.stack(
            [enlarge(ndi.median_filter(hue[::step, ::step, c], 41, mode="nearest")) for c in range(3)], -1
        )
        paper_light = enlarge(ndi.percentile_filter(light[::step, ::step], 75, 41, mode="nearest"))
        mask = ((abs(hue - paper_hue).sum(-1) > 0.16) | (light < 0.33 * paper_light)) & ~outside
        r = max(1, int(round(0.45 * scale)))  # removes the lines of the grid
        y, x = np.ogrid[-r : r + 1, -r : r + 1]
        disc = x * x + y * y <= r * r
        mask = ndi.binary_fill_holes(ndi.binary_closing(ndi.binary_opening(mask, disc), disc))
        labels, _ = ndi.label(mask)
        regions = []
        for i, box in enumerate(ndi.find_objects(labels), 1):
            rows = np.argwhere(labels[box] == i)
            if len(rows) / scale**2 >= min_area:
                xy = np.c_[rows[:, 1] + box[1].start + 0.5, rows[:, 0] + box[0].start + 0.5]
                regions.append(xy / scale + corner)
        return sorted(regions, key=len, reverse=True)


def principal_axis(points):
    """Centre, long direction and normal of a set of points."""
    centre = points.mean(0)
    u = np.linalg.eigh(np.cov((points - centre).T))[1][:, 1]
    return centre, u, np.array([-u[1], u[0]])
