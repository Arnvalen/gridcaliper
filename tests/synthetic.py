"""Photos of objects whose dimensions are known exactly.

A pinhole camera looks at graph paper. A round or hexagonal body lies on it, with a shadow, blur and noise.
"""

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

FLAT = np.cos(np.pi / 6)


def render(
    path,
    profile=None,
    section="round",
    colour=(0.05, 0.12, 0.45),
    card=None,
    height=170.0,
    tilt=(3, -6),
    angle=-35.0,
    slope=0.0,
    size=(2400, 1800),
    blur=1.2,
    focal=True,
    grid=True,
):
    """profile: [(distance to the thin end, diameter), ...] in mm. slope: tilt of the axis of a tapered body.

    card: (width, length) in mm of a flat dark card drawn on the paper instead of a body.
    """
    width, rows = size
    f = 26 / 43.27 * np.hypot(width, rows)
    ax, ay = np.radians(tilt)
    rx = np.array([[1, 0, 0], [0, np.cos(ax), -np.sin(ax)], [0, np.sin(ax), np.cos(ax)]])
    ry = np.array([[np.cos(ay), 0, np.sin(ay)], [0, 1, 0], [-np.sin(ay), 0, np.cos(ay)]])
    rotation = rx @ ry
    looking = np.array([0, 0, -1.0]) @ rotation.T
    camera = looking * height / looking[2]
    camera[2] = height
    u = np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])
    n = np.array([-u[1], u[0]])

    if profile is not None:
        px, pd = np.array(profile, float).T
        origin = -u * px[-1] / 2
        largest = pd.max() / 2
        centre_height = largest * (FLAT if section == "hex" else 1)
        where_largest = px[pd.argmax()]

    def colour_at(col, row):
        ray = np.stack([(col - width / 2) / f, (row - rows / 2) / f, -np.ones_like(col)], -1) @ rotation.T
        t = -camera[2] / ray[..., 2]
        x, y = camera[0] + t * ray[..., 0], camera[1] + t * ray[..., 1]
        image = np.ones(x.shape + (3,)) * [0.74, 0.67, 0.60]
        s, across = x * u[0] + y * u[1], x * n[0] + y * n[1]
        if profile is not None:
            shadow = np.exp(-(((across + 1.6 * largest) / (1.3 * largest)) ** 2) / 2) * (abs(s) < px[-1] / 2)
            image *= (1 - 0.45 * shadow)[..., None]
        if grid:
            to_line = np.minimum(abs((x + 2) % 4 - 2), abs((y + 2) % 4 - 2))
            image[to_line < 0.11] *= 0.62
        if card is not None:
            image[(abs(s) < card[1] / 2) & (abs(across) < card[0] / 2)] = colour
        if profile is None:
            return image

        # march along each ray around its closest approach to the axis
        e0, q0 = (camera[:2] - origin) @ n, (camera[:2] - origin) @ u
        de, dq, dz = ray[..., :2] @ n, ray[..., :2] @ u, ray[..., 2]
        z0 = camera[2] - centre_height
        closest = -(e0 * de + z0 * dz) / (de**2 + dz**2)
        near = abs(e0 + closest * de) < 1.1 * largest
        march = closest[near][:, None] + np.linspace(-1.3, 1.3, 201) * largest
        e = e0 + march * de[near][:, None]
        q = q0 + march * dq[near][:, None]
        z = camera[2] + march * dz[near][:, None] - (centre_height + slope * (q - where_largest))
        radius = np.interp(q, px, pd / 2, left=0, right=0)
        if section == "hex":
            inside = np.maximum(abs(z), np.maximum(abs(e * FLAT + z / 2), abs(e * FLAT - z / 2))) < radius * FLAT
        else:
            inside = e**2 + z**2 < radius**2
        hit, first = inside.any(1), inside.argmax(1)
        i = np.arange(len(first))
        facing = np.clip(z[i, first] / np.maximum(radius[i, first], 0.1), 0, 1)
        shade = np.where(facing > 0.8, 1, 0.75) if section == "hex" else 0.35 + 0.65 * facing
        image[np.nonzero(near)[0][hit], np.nonzero(near)[1][hit]] = (np.array(colour) * shade[:, None])[hit]
        return image

    out = np.zeros((rows, width, 3))
    for start in range(0, rows, 100):
        row, col = np.mgrid[start : min(rows, start + 100), 0:width].astype(float)
        samples = [colour_at(col + a, row + b) ** 2.2 for a in (0.25, 0.75) for b in (0.25, 0.75)]
        out[start : start + 100] = np.mean(samples, 0)
    out = np.stack([ndi.gaussian_filter(out[..., c], blur) for c in range(3)], -1) ** (1 / 2.2)
    out += np.random.default_rng(0).normal(0, 0.012, out.shape)
    exif = Image.Exif()
    if focal:
        exif.get_ifd(0x8769)[41989] = 26
    Image.fromarray((out.clip(0, 1) * 255).astype(np.uint8)).save(path, quality=92, exif=exif)
    return path
