import numpy as np
import pytest
from synthetic import render

from gridcaliper import Photo
from gridcaliper.errors import MeasurementError


def test_grid_and_camera(card):
    photo = Photo(card)
    assert len(photo.crossings) > 1000
    assert np.median(photo.error) < 0.02
    assert photo.camera_position[2] == pytest.approx(170, abs=0.5)
    assert not photo.warnings()


def test_paper_and_photo_are_inverse(card):
    photo = Photo(card)
    points = np.array([[-30.0, 12.0], [0, 0], [25, -40]])
    assert photo.camera.to_paper(photo.camera.to_photo(points)) == pytest.approx(points, abs=1e-6)


def test_missing_focal_length_is_reported(tmp_path):
    photo = Photo(render(tmp_path / "p.jpg", card=(30, 60), size=(1600, 1200), height=140, focal=False))
    assert any("focal" in w for w in photo.warnings())
    assert np.median(photo.error) < 0.05


def test_plain_paper_is_refused(tmp_path):
    with pytest.raises(MeasurementError, match="grid"):
        Photo(render(tmp_path / "p.jpg", card=(30, 60), size=(1600, 1200), grid=False))
