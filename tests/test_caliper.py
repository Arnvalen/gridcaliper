import numpy as np
import pytest

from gridcaliper import Photo, caliper


@pytest.fixture(scope="module")
def flat(card):
    photo = Photo(card)
    region = photo.objects()[0]
    centre = region.mean(0)
    angle = np.radians(25)
    return photo, centre, np.array([np.cos(angle), np.sin(angle)])


@pytest.mark.parametrize("size, turn", [(60, 0), (30, 90)])
def test_card(flat, size, turn):
    photo, centre, u = flat
    direction = u if turn == 0 else np.array([-u[1], u[0]])
    a, b = centre - direction * (size / 2 - 0.7), centre + direction * (size / 2 + 0.6)  # rough points
    distance, spread, _ = caliper(photo, a, b)
    assert distance == pytest.approx(size, abs=0.06)
    assert spread < 0.05


def test_height_shrinks_the_distance(flat):
    photo, centre, u = flat
    a, b = centre - u * 30, centre + u * 30
    low, _, _ = caliper(photo, a, b)
    high, _, _ = caliper(photo, a, b, height=17)
    assert high / low == pytest.approx(1 - 17 / photo.camera_position[2], abs=1e-3)
