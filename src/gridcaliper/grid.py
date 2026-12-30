# Copyright 2026 Arnvalen, https://github.com/Arnvalen/gridcaliper
# SPDX-License-Identifier: Apache-2.0
"""Find the grid of the paper in a photo and fit the camera to it.

1. `line_map` keeps thin dark lines and ignores shadows.
2. `find_seeds` reads the pitch and the two directions of the grid in a Fourier transform.
3. `grow_lattice` follows the grid from crossing to crossing, around the object.
4. `fit_camera` fits perspective and lens distortion on all the crossings.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from scipy import ndimage as ndi
from scipy.optimize import least_squares

from .errors import MeasurementError

FOCAL_LENGTH_35MM = 41989  # EXIF tag
FULL_FRAME_DIAGONAL = 43.27  # mm


def load(path):
    """Return the image as floats in 0..1 and its focal length in pixels (None if unknown)."""
    try:
        image = Image.open(path)
    except UnidentifiedImageError:
        raise MeasurementError(f"{path} is not a readable image. Convert it to JPEG first (iPhone: HEIC).") from None
    focal_35mm = image.getexif().get_ifd(0x8769).get(FOCAL_LENGTH_35MM)
    image = ImageOps.exif_transpose(image).convert("RGB")
    pixels = np.asarray(image, np.float32) / 255
    height, width = pixels.shape[:2]
    focal = float(focal_35mm) * np.hypot(width, height) / FULL_FRAME_DIAGONAL if focal_35mm else None
    return pixels, focal


def line_map(pixels, sigma):
    """Thin dark lines: darkness relative to the neighbourhood, divided by the local contrast."""
    grey = pixels @ np.array([0.35, 0.45, 0.2], np.float32)
    background = ndi.gaussian_filter(grey, sigma)
    detail = np.clip(background - ndi.gaussian_filter(grey, max(0.7, sigma / 16)), -0.1, 0.1)
    return detail / (np.sqrt(ndi.gaussian_filter(detail * detail, 2 * sigma)) + 0.004)


def find_seeds(lines):
    """Candidate grids as (score, x, y, frequency 1, frequency 2), best first."""
    height, width = lines.shape
    size = int(min(height, width) / 4)
    window = np.outer(np.hanning(size), np.hanning(size))
    fy = np.fft.fftfreq(2 * size)[:, None]
    fx = np.fft.rfftfreq(2 * size)[None]
    radius = np.hypot(fx, fy)
    seeds = []
    for y in range(0, height - size + 1, size // 2):
        for x in range(0, width - size + 1, size // 2):
            tile = lines[y : y + size, x : x + size] * window
            power = ndi.gaussian_filter(abs(np.fft.rfft2(tile, s=(2 * size, 2 * size))), 1)
            power[(radius < 2.2 / size) | (radius > 0.2)] = 0
            peaks = np.argwhere((ndi.maximum_filter(power, 9) == power) & (power > 0.12 * power.max()))
            if len(peaks) < 2:
                continue

            def value(f):
                row, col = (f[1], f[0]) if f[0] >= 0 else (-f[1], -f[0])
                where = [[(row * 2 * size) % (2 * size)], [col * 2 * size]]
                return float(ndi.map_coordinates(power, where, order=1)[0])

            strongest = power[peaks[:, 0], peaks[:, 1]].argsort()[::-1][:14]
            peaks = [(np.array([fx[0, j], fy[i, 0]]), power[i, j]) for i, j in peaks[strongest]]
            for a in range(len(peaks)):
                for b in range(a):
                    p, q = peaks[a][0], peaks[b][0]
                    length_p, length_q = np.hypot(*p), np.hypot(*q)
                    cosine = abs(p @ q) / length_p / length_q
                    if cosine > 0.45 or not 0.6 < length_p / length_q < 1.67:
                        continue
                    # A true pair also explains its harmonics, and nothing strong sits at half its frequency.
                    score = min(peaks[a][1], peaks[b][1]) * (1 - cosine)
                    score += 0.3 * (value(2 * p) + value(2 * q)) - 1.5 * (value(p / 2) + value(q / 2))
                    seeds.append((score, x + size / 2, y + size / 2, p, q))
    return sorted(seeds, key=lambda seed: -seed[0])


def refine_crossings(lines, points, a, b):
    """Move each point onto its crossing. `a` and `b` are the local lattice vectors, in pixels.

    Returns the points and a sharpness (about 1 for a clean crossing).
    """
    points = points.copy()
    along = np.linspace(-0.42, 0.42, 25)
    along = along[abs(along) > 0.08]
    across = np.linspace(-0.3, 0.3, 49)
    rows = np.arange(len(points))
    shifts, sharpness = [], []
    for u, v in ((a, b), (b, a)):  # line along u, shift searched along v
        where = (
            points[:, None, None]
            + along[None, None, :, None] * u[:, None, None]
            + across[None, :, None, None] * v[:, None, None]
        )
        samples = ndi.map_coordinates(lines, [where[..., 1], where[..., 0]], order=1, cval=0).clip(-3, 3)
        profile = ndi.gaussian_filter1d(np.median(samples, 2), 1.2, axis=1)
        k = profile.argmax(1).clip(2, 46)
        before, peak, after = profile[rows, k - 2], profile[rows, k], profile[rows, k + 2]
        curvature = before - 2 * peak + after
        offset = np.where(abs(curvature) > 1e-6, (before - after) / (2 * curvature + 1e-12), 0).clip(-1, 1) * 2
        shifts.append(across[0] + (k + offset) * (across[1] - across[0]))
        sharpness.append(peak - np.median(profile, 1))
    points += shifts[0][:, None] * b + shifts[1][:, None] * a
    return points, np.minimum(*sharpness)


def grow_lattice(lines, seed, threshold=0.55):
    """Follow the grid from one crossing to its neighbours. Returns integer indices and pixel positions."""
    _, x, y, p, q = seed
    basis = np.linalg.inv(np.array([p, q]))
    a, b = basis[:, 0], basis[:, 1]
    steps = np.arange(-0.5, 0.5, 0.05)
    start = np.array([[x, y]]) + np.array([i * a + j * b for i in steps for j in steps])
    start, sharpness = refine_crossings(lines, start, np.tile(a, (len(start), 1)), np.tile(b, (len(start), 1)))
    found = {(0, 0): start[sharpness.argmax()]}
    vectors = {(0, 0): (a, b)}
    front, rejected = [(0, 0)], set()
    height, width = lines.shape
    while front:
        candidates = {}
        for node in front:
            a, b = vectors[node]
            for step, vector in (((1, 0), a), ((-1, 0), -a), ((0, 1), b), ((0, -1), -b)):
                target = (node[0] + step[0], node[1] + step[1])
                if target not in found and target not in rejected:
                    candidates.setdefault(target, []).append((found[node] + vector, a, b))
        if not candidates:
            break
        targets = list(candidates)
        guess, va, vb = (np.array([np.mean([c[i] for c in candidates[t]], 0) for t in targets]) for i in range(3))
        points, _ = refine_crossings(lines, guess, va, vb)
        points, sharpness = refine_crossings(lines, points, va, vb)
        jump = np.hypot(*(points - guess).T) / np.hypot(*va.T)
        front = []
        for i, target in enumerate(targets):
            inside = 8 < points[i, 0] < width - 8 and 8 < points[i, 1] < height - 8
            if sharpness[i] < threshold or jump[i] > 0.16 or not inside:
                rejected.add(target)
                continue
            found[target] = points[i]
            local = [va[i] * 2], [vb[i] * 2]
            for step, axis in (((1, 0), 0), ((0, 1), 1)):
                for sign in (1, -1):
                    neighbour = (target[0] + sign * step[0], target[1] + sign * step[1])
                    if neighbour in found:
                        local[axis].append(sign * (found[neighbour] - points[i]))
            vectors[target] = tuple(np.sum(v, 0) / (len(v) + 1) for v in local)
            front.append(target)
    index = np.array(list(found))
    return index, np.array([found[tuple(i)] for i in index])


class Camera:
    """Maps the paper (mm, z = 0) to the photo (pixels) and back: a homography and two radial terms."""

    def __init__(self, params, centre, focal):
        self.homography = np.append(params[:8], 1).reshape(3, 3)
        self.k1, self.k2 = params[8:10]
        self.centre, self.focal = np.asarray(centre, float), focal

    def _distort(self, u):
        r2 = (u**2).sum(-1, keepdims=True)
        return 1 + self.k1 * r2 + self.k2 * r2 * r2

    def to_photo(self, paper):
        q = np.asarray(paper, float) @ self.homography[:, :2].T + self.homography[:, 2]
        u = q[..., :2] / q[..., 2:]
        return self.centre + self.focal * u * self._distort(u)

    def to_paper(self, photo):
        distorted = (np.asarray(photo, float) - self.centre) / self.focal
        u = distorted.copy()
        for _ in range(12):
            u = distorted / self._distort(u)
        inverse = np.linalg.inv(self.homography)
        q = u @ inverse[:, :2].T + inverse[:, 2]
        return q[..., :2] / q[..., 2:]

    def position(self):
        """Optical centre in paper coordinates, in mm. z is the height above the paper."""
        m = self.homography
        m = m / np.sqrt(np.linalg.norm(m[:, 0]) * np.linalg.norm(m[:, 1]))
        m = m * np.sign(m[2, 2])
        r1 = m[:, 0] / np.linalg.norm(m[:, 0])
        r2 = m[:, 1] - r1 * (r1 @ m[:, 1])
        r2 /= np.linalg.norm(r2)
        x, y, z = -np.c_[r1, r2, np.cross(r1, r2)].T @ m[:, 2]
        return np.array([x, y, abs(z)])


def _homography(paper, photo):
    rows = []
    for (x, y), (a, b) in zip(paper, photo):
        rows.append([x, y, 1, 0, 0, 0, -a * x, -a * y, -a])
        rows.append([0, 0, 0, x, y, 1, -b * x, -b * y, -b])
    h = np.linalg.svd(np.array(rows))[2][-1]
    return h / h[8]


def fit_camera(index, points, shape, focal, pitch):
    """Fit the camera on all the crossings and drop the wrong ones.

    Returns the camera, the paper coordinates (mm) and the mask of the crossings kept.
    """
    height, width = shape
    centre = np.array([(width - 1) / 2, (height - 1) / 2])
    focal = focal or float(max(height, width))
    # x to the right of the photo and y to the bottom, so that the paper is never mirrored
    direction = np.linalg.lstsq(np.c_[index, np.ones(len(index))], points, rcond=None)[0][:2]
    if abs(direction[0, 0]) < abs(direction[1, 0]):
        index, direction = index[:, ::-1], direction[::-1]
    index = index * np.where([direction[0, 0] < 0, direction[1, 1] < 0], -1, 1)
    paper = index * float(pitch)
    paper -= (paper.mean(0) / pitch).round() * pitch

    sample = np.linspace(0, len(paper) - 1, min(400, len(paper))).astype(int)
    params = np.append(_homography(paper[sample], (points[sample] - centre) / focal)[:8], [0, 0])
    keep = np.ones(len(paper), bool)
    for _ in range(4):
        fit = least_squares(
            lambda p: (Camera(p, centre, focal).to_photo(paper[keep]) - points[keep]).ravel(),
            params,
            x_scale=np.maximum(abs(params), 1e-7),
            loss="soft_l1",
            f_scale=0.7,
            max_nfev=60,
        )
        params = fit.x
        error = np.hypot(*(Camera(params, centre, focal).to_photo(paper) - points).T)
        keep = error < 4 * max(np.median(error[keep]) * 1.5, 0.3)
    return Camera(params, centre, focal), paper, keep


def _shrink(pixels, factor):
    if factor <= 1:
        return pixels
    return ndi.uniform_filter(pixels, (factor, factor, 1))[factor // 2 :: factor, factor // 2 :: factor]


def locate_grid(pixels):
    """All the crossings of the grid: integer indices and pixel positions, at full resolution."""
    height, width = pixels.shape[:2]
    best = None
    for target, sigma in ((1000, 4), (1000, 8), (1000, 16), (2000, 5)):  # the squares can be small or large
        factor = max(1, int(round(max(height, width) / target)))
        lines = line_map(_shrink(pixels, factor), sigma)
        tried = []
        for seed in find_seeds(lines)[:40]:
            _, x, y, p, _ = seed
            if any(np.hypot(x - t[1], y - t[2]) < 30 and abs(abs(p) - abs(t[3])).max() < 0.004 for t in tried):
                continue
            tried.append(seed)
            index, points = grow_lattice(lines, seed)
            area = len(index) * abs(np.linalg.det(np.linalg.inv(np.array(seed[3:5])))) * factor**2
            if best is None or area > best[0] * 1.05:
                best = area, index, points * factor + factor // 2
            if len(tried) >= 3:
                break
        if best and best[0] > 0.35 * height * width:
            break
    if not best or len(best[1]) < 20:
        raise MeasurementError("No grid found. At least 20 sharp crossings must be visible: move closer, avoid blur.")

    area, index, points = best
    lines = line_map(pixels, np.sqrt(area / len(index)) / 6)
    for _ in range(2):
        position = {tuple(i): p for i, p in zip(index, points)}

        def vectors(di, dj):
            out = []
            for (i, j), p in zip(index, points):
                ahead, behind = (i + di, j + dj), (i - di, j - dj)
                count = (ahead in position) + (behind in position)
                out.append((position.get(ahead, p) - position.get(behind, p)) / max(1, count))
            return np.array(out)

        a, b = vectors(1, 0), vectors(0, 1)
        good = (np.hypot(*a.T) > 5) & (np.hypot(*b.T) > 5)
        index, points, a, b = index[good], points[good], a[good], b[good]
        points, sharpness = refine_crossings(lines, points, a, b)
        index, points = index[sharpness > 0.4], points[sharpness > 0.4]
    return index, points
