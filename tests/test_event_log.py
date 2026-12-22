"""The event log, which records when each flood event was first seen."""

import json
from datetime import date, datetime, timezone

import polars as pl
import pytest

import floodnet


@pytest.fixture
def files(tmp_path):
    """Return a function that writes an events CSV, a log and a manifest."""

    def write(events, log, downloaded_at="2024-08-01"):
        """`events` lists (sensor, start day); `log` lists (sensor, day, first seen)."""
        paths = [tmp_path / n for n in ("events.csv", "log.csv", "manifest.json")]
        pl.DataFrame(
            [
                {
                    "sensor_id": sensor,
                    "flood_start_time": datetime(2024, 7, day, 12),
                    "flood_end_time": datetime(2024, 7, day, 13),
                }
                for sensor, day in events
            ]
        ).write_csv(paths[0])
        pl.DataFrame(
            [
                {
                    "sensor_id": sensor,
                    "flood_start_time": datetime(2024, 7, day, 12),
                    "first_seen": first_seen,
                }
                for sensor, day, first_seen in log
            ]
        ).write_csv(paths[1])
        entry = {"dataset_id": "aq7i-eu5q", "downloaded_at": downloaded_at}
        paths[2].write_text(json.dumps({"datasets": [entry]}))
        return paths

    return write


JULY, AUGUST = date(2024, 7, 15), date(2024, 8, 1)


def test_new_events_are_logged_once(files):
    events, log, _ = files([("a", 1), ("b", 2)], [("a", 1, JULY)])

    assert floodnet.update_event_log(events, log) == 1
    assert floodnet.update_event_log(events, log) == 0

    saved = pl.read_csv(log, try_parse_dates=True)
    today = datetime.now(timezone.utc).date()
    assert saved["sensor_id"].to_list() == ["a", "b"]
    # The date already logged is kept.
    assert saved["first_seen"][0] == JULY
    assert (today - saved["first_seen"][1]).days in (0, 1)


def test_missing_event_stops_the_update_and_leaves_the_log_alone(files):
    events, log, _ = files([("b", 2)], [("a", 1, JULY)])
    before = log.read_bytes()

    with pytest.raises(ValueError, match="missing from the download"):
        floodnet.update_event_log(events, log)

    assert log.read_bytes() == before


def test_missing_event_can_be_dropped_on_purpose(files):
    events, log, _ = files([("b", 2)], [("a", 1, JULY)])

    assert floodnet.update_event_log(events, log, allow_missing=True) == 1
    assert pl.read_csv(log)["sensor_id"].to_list() == ["b"]


def test_missing_log_is_an_error(files, tmp_path):
    events, _, _ = files([("a", 1)], [("a", 1, JULY)])

    with pytest.raises(FileNotFoundError, match="Restore it"):
        floodnet.update_event_log(events, tmp_path / "gone.csv")


def test_latest_batch_is_the_newest_first_seen(files):
    paths = files([("a", 1), ("b", 2)], [("a", 1, JULY), ("b", 2, AUGUST)])

    assert floodnet.latest_new_events(*paths)["sensor_id"].to_list() == ["b"]


def test_latest_batch_says_when_the_download_added_nothing(files, capsys):
    paths = files([("a", 1)], [("a", 1, JULY)], downloaded_at="2024-08-15")

    floodnet.latest_new_events(*paths)

    assert "added no new events" in capsys.readouterr().out


def test_latest_batch_refuses_unlogged_events(files):
    paths = files([("a", 1), ("b", 2)], [("a", 1, JULY)])

    with pytest.raises(ValueError, match="update_event_log"):
        floodnet.latest_new_events(*paths)


def test_previous_cutoff_ignores_the_latest_batch(files):
    events, log, _ = files(
        [("a", 1), ("b", 3), ("c", 9)],
        [("a", 1, JULY), ("b", 3, JULY), ("c", 9, AUGUST)],
    )

    cutoff = floodnet.previous_cutoff(events, log)

    assert cutoff == datetime(2024, 7, 3, 13, tzinfo=timezone.utc)


def test_previous_cutoff_needs_two_batches(files):
    events, log, _ = files([("a", 1)], [("a", 1, JULY)])

    with pytest.raises(ValueError, match="only one batch"):
        floodnet.previous_cutoff(events, log)
