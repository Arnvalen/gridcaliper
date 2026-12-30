import pytest
from synthetic import render

HANDLE = [(0, 0.7), (2, 2.4), (9, 6), (20, 9.6), (45, 9.6), (60, 8.4), (125, 7.6), (130, 7)]  # tapered, round
HANDLE_SLOPE = (3.8 - 4.8) / (125 - 45)  # it rests on x = 45 and x = 125
BAR = [(0, 4), (12, 6.2), (14, 8.3), (125, 8.3), (125.1, 6.2), (130, 6.2)]  # hexagonal pen


@pytest.fixture(scope="session")
def handle(tmp_path_factory):
    return render(tmp_path_factory.mktemp("photos") / "handle.jpg", HANDLE, slope=HANDLE_SLOPE)


@pytest.fixture(scope="session")
def bar(tmp_path_factory):
    path = tmp_path_factory.mktemp("photos") / "bar.jpg"
    return render(path, BAR, section="hex", colour=(0.85, 0.5, 0.02), height=190, tilt=(-5, 4), angle=40)


@pytest.fixture(scope="session")
def card(tmp_path_factory):
    return render(tmp_path_factory.mktemp("photos") / "card.jpg", card=(30, 60), angle=25)
