import numpy as np
import pytest
from conftest import BAR, HANDLE

from gridcaliper import Photo, combine, measure_round
from gridcaliper.errors import MeasurementError
from gridcaliper.round import resting_axis


def true_diameter(shape, x):
    return np.interp(x, *zip(*shape))


@pytest.fixture(scope="module")
def handle_profile(handle):
    return measure_round(Photo(handle))


@pytest.mark.parametrize("x", [25, 40, 80, 100, 120])
def test_tapered_handle(handle_profile, x):
    k = abs(handle_profile.x - x) < 1.5
    assert np.median(handle_profile.diameter[k]) == pytest.approx(true_diameter(HANDLE, x), abs=0.08)


def test_height_correction_is_needed(handle_profile):
    k = abs(handle_profile.x - 40) < 1.5
    assert np.median(handle_profile.seen[k]) > 9.6 + 0.25
    height = np.interp([40, 120], handle_profile.x, handle_profile.axis_height)
    assert height == pytest.approx([4.86, 3.86], abs=0.1)  # the axis leans


def test_length(handle_profile):
    assert handle_profile.length == pytest.approx(130, abs=1)


@pytest.mark.parametrize("x", [20, 60, 110])
def test_hexagonal_bar(bar, x):
    assert measure_round(Photo(bar), "hex").at(x) == pytest.approx(true_diameter(BAR, x), abs=0.08)


def test_axis_by_hand_and_flip(handle, handle_profile):
    view = handle_profile.view
    start = view["centre"] + view["origin"] * view["u"]
    end = start + 130 * view["u"]
    by_hand = measure_round(Photo(handle), axis=(start, end), width=10)
    assert by_hand.at(40) == pytest.approx(handle_profile.at(40), abs=0.05)
    flipped = measure_round(Photo(handle), flip=True)
    assert flipped.at(90) == pytest.approx(9.6, abs=0.1)


def test_combine(handle_profile):
    same, difference = combine([handle_profile, handle_profile])
    assert difference == pytest.approx(0, abs=1e-6)
    assert same.at(40) == pytest.approx(handle_profile.at(40), abs=0.02)


def test_nothing_elongated(card, tmp_path):
    with pytest.raises(MeasurementError, match="--axis"):
        measure_round(Photo(card), rank=5)


def test_resting_axis_touches_two_points():
    x = np.linspace(0, 100, 401)
    radius = np.interp(x, [0, 10, 30, 90, 100], [1, 5, 5, 3, 2])
    slope, offset = resting_axis(x, radius)
    height = slope * x + offset
    assert (height >= radius - 1e-9).all()
    assert height[120] == pytest.approx(5) and height[360] == pytest.approx(3)
