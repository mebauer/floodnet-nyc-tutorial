"""Setup shared by every test: no network, no pauses, no leftover figures."""

from datetime import datetime, timedelta, timezone

import matplotlib
import polars as pl
import pytest
import requests

# Draw to memory, so the tests need no display. This runs before pyplot loads.
matplotlib.use("Agg")

import floodnet  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that would contact a real server."""

    def refuse(self, method, url, *args, **kwargs):
        raise AssertionError(f"A test tried to reach the network: {method} {url}")

    monkeypatch.setattr(requests.Session, "request", refuse)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    """Skip the pauses between requests, and return the ones asked for."""
    pauses = []
    monkeypatch.setattr("floodnet.data.time.sleep", pauses.append)
    return pauses


@pytest.fixture(autouse=True)
def clean_matplotlib():
    """Undo style changes and close figures after each test."""
    import matplotlib.pyplot as plt

    with matplotlib.rc_context():
        yield
    plt.close("all")


class FakeResponse:
    """The parts of a `requests` response that the package uses."""

    def __init__(
        self, text="", content=None, status_code=200, headers=None, json_data=None
    ):
        self.text = text
        self.content = text.encode() if content is None else content
        self.status_code = status_code
        self.ok = status_code < 400
        self.headers = headers or {}
        self.url = "https://example.test/"
        self._json = json_data

    def json(self):
        return self._json

    def raise_for_status(self):
        if not self.ok:
            raise requests.HTTPError(f"status {self.status_code}")


@pytest.fixture
def fake_response():
    """Return the `FakeResponse` class, to build a server's answers with."""
    return FakeResponse


@pytest.fixture
def utc():
    """Return a function that builds a UTC datetime."""
    return lambda *args: datetime(*args, tzinfo=timezone.utc)


@pytest.fixture
def make_events():
    """Return a function that builds a flood-events frame.

    Each event is `(sensor_id, start, minutes, peak_inches)`, with `start` a naive
    UTC datetime, as in the published CSV. Its profile rises from 0 to the peak
    halfway through, then falls back to 0.
    """

    def build(*events):
        rows = [
            {
                "sensor_id": sensor_id,
                "sensor_name": f"Name {sensor_id}",
                "flood_start_time": start,
                "flood_end_time": start + timedelta(minutes=minutes),
                "max_depth_inches": float(peak),
                "flood_profile_time_secs": [0.0, minutes * 30.0, minutes * 60.0],
                "flood_profile_depth_inches": [0.0, float(peak), 0.0],
            }
            for sensor_id, start, minutes, peak in events
        ]
        return floodnet.to_local_time(pl.DataFrame(rows))

    return build
