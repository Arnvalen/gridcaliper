# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Two-point caliper: distance between two sharp edges."""

from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi


def caliper(photo, first, second, height=0.0, reach=1.5, band=0.6):
    """Distance between the sharp edges closest to two rough points, measured along the line joining them.

    `height` is the height of the edges above the paper (mm). Without it, a raised edge looks too far out.
    `reach` is how far an edge is searched from each point, `band` the half width that is averaged.
    Returns the distance, its spread along the edges, and the two points found on the paper.
    """
    first, second = np.asarray(first, float), np.asarray(second, float)
    u = (second - first) / np.hypot(*(second - first))
    n = np.array([-u[1], u[0]])
    step = 0.02
    along = np.arange(-reach, reach + step / 2, step)
    across = np.linspace(-band, band, 25)
    shift, spread = [], []
    for point in (first, second):
        where = point + across[:, None, None] * n + along[None, :, None] * u
        light = np.nan_to_num(photo.sample(where, 0.6) ** 2.2)
        edge = np.sqrt(sum(ndi.gaussian_filter1d(light[..., c], 0.08 / step, axis=1, order=1) ** 2 for c in range(3)))
        k = int((edge.mean(0) * np.exp(-((along / reach) ** 2))).argmax())
        near = max(0, k - 15)
        rows = near + edge[:, near : k + 16].argmax(1)
        shift.append(along[k])
        spread.append(np.std(along[rows]))
    ends = first + shift[0] * u, second + shift[1] * u
    scale = 1 - height / photo.camera_position[2]
    return float(np.hypot(*(ends[1] - ends[0])) * scale), float(np.hypot(*spread)), ends
