from collections import Counter

import numpy as np
import pytest

from gridcaliper.export import outline, solid, write_csv, write_scad, write_stl
from gridcaliper.round import RoundProfile


@pytest.fixture
def cylinder():
    x = np.arange(0, 50, 0.25)
    d = np.where((x > 20) & (x < 28), 7.8, 8.0)  # printed text: a short and shallow dip
    ones = np.ones_like(x)
    return RoundProfile(x, d, d, 4 * ones, ones, 50.0, "round", False)


def test_outline_ignores_printed_text(cylinder):
    assert outline(cylinder)[:, 1] == pytest.approx(8.0)
    assert len(outline(cylinder)) < 6


def test_solid_is_closed_and_has_the_right_volume(cylinder):
    triangles = solid(cylinder)
    edges = Counter()
    for triangle in triangles.round(6):
        corners = [tuple(c) for c in triangle]
        for a, b in zip(corners, corners[1:] + corners[:1]):
            edges[a, b] += 1
    assert all(count == 1 and edges[b, a] == 1 for (a, b), count in edges.items())
    volume = np.einsum("ij,ij->i", triangles[:, 0], np.cross(triangles[:, 1], triangles[:, 2])).sum() / 6
    assert volume == pytest.approx(np.pi * 16 * 50, rel=2e-3)


def test_files(cylinder, tmp_path):
    write_csv(cylinder, tmp_path / "a.csv")
    write_scad(cylinder, tmp_path / "a.scad")
    write_stl(cylinder, tmp_path / "a.stl", clearance=0.2)
    assert (tmp_path / "a.csv").read_text().startswith("distance_mm,diameter_mm")
    assert "module part(clearance = 0)" in (tmp_path / "a.scad").read_text()
    size = (tmp_path / "a.stl").stat().st_size
    assert size == 84 + 50 * len(solid(cylinder))
