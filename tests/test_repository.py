"""The package, the notebooks and the saved data fit together."""

import ast
import json
import subprocess
import sys
from pathlib import Path

import polars as pl
import pytest

import floodnet

ROOT = Path(__file__).parent.parent
NOTEBOOKS = sorted((ROOT / "notebooks").glob("[0-9][0-9]-*.ipynb"))


# --- The package


def test_public_names_exist_and_are_listed_once():
    assert len(floodnet.__all__) == len(set(floodnet.__all__))
    assert [name for name in floodnet.__all__ if not hasattr(floodnet, name)] == []


def test_package_imports_without_the_optional_libraries():
    # A None entry in `sys.modules` makes that import fail.
    optional = ["geopandas", "pandas", "pyarrow", "pyswmm", "rasterio", "statsmodels"]
    code = f"import sys; sys.modules.update(dict.fromkeys({optional})); import floodnet"

    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )

    assert result.returncode == 0, result.stderr


# --- The notebooks


def test_notebooks_are_found():
    assert NOTEBOOKS


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.stem)
def test_notebook_uses_only_public_names(path):
    """Catch a renamed or removed function without running the notebook."""
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    unknown = set()
    for cell in cells:
        if cell["cell_type"] != "code":
            continue
        lines = "".join(cell["source"]).splitlines()
        # Jupyter commands such as `%matplotlib inline` aren't Python.
        code = "\n".join(
            "" if line.lstrip().startswith(("%", "!")) else line for line in lines
        )
        for node in ast.walk(ast.parse(code)):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "floodnet"
                and node.attr not in floodnet.__all__
            ):
                unknown.add(node.attr)

    assert unknown == set()


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.stem)
def test_notebook_is_listed_in_the_readme(path):
    assert path.name in (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.stem)
def test_notebook_was_run_in_order(path):
    """Catch outputs saved from a partial or out-of-order run."""
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    # Jupyter never numbers an empty code cell.
    counts = [
        cell["execution_count"]
        for cell in cells
        if cell["cell_type"] == "code" and "".join(cell["source"]).strip()
    ]

    assert counts == list(range(1, len(counts) + 1))


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda path: path.stem)
def test_notebook_has_no_error_outputs(path):
    cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
    errors = [
        output["ename"]
        for cell in cells
        if cell["cell_type"] == "code"
        for output in cell["outputs"]
        if output["output_type"] == "error"
    ]

    assert errors == []


# --- The saved data, which each refresh replaces


@pytest.fixture(scope="module")
def saved():
    """Return the flood events, sensor metadata and event log in `data/`."""
    names = ["flood-events", "sensor-metadata", "event-log"]
    return [
        pl.read_csv(
            ROOT / "data" / f"{name}.csv",
            infer_schema_length=None,
            try_parse_dates=True,
        )
        for name in names
    ]


def test_saved_events_have_unique_keys_and_a_sensor(saved):
    events, sensors, _ = saved

    assert not events.select(floodnet.EVENT_KEY).is_duplicated().any()
    assert not sensors["sensor_id"].is_duplicated().any()
    assert events.join(sensors, on="sensor_id", how="anti").is_empty()


def test_event_log_lists_exactly_the_saved_events(saved):
    events, _, log = saved

    assert log.height == events.height
    assert events.join(log, on=floodnet.EVENT_KEY, how="anti").is_empty()


def test_saved_columns_mean_what_the_notebooks_assume(saved):
    events, sensors, _ = saved

    # Timestamps load as datetimes with no offset, which `to_local_time` reads
    # as UTC (METHODS.md, "Time zones").
    assert events.schema["flood_start_time"] == pl.Datetime("us")
    assert set(sensors["tidally_influenced"].unique()) == {"Yes", "No"}
    # FloodNet's event floor is 10 mm (METHODS.md, "Event").
    assert events["max_depth_inches"].min() > 10 / 25.4
