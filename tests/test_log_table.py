"""Exercise the public LogTable contracts: row access, namespaces, merging and the log formats."""

from collections import UserDict
from typing import get_args

import numpy as np
import pandas as pd
import pytest

from nenv.Bid import Bid
from nenv.utils.LogTable import LogFormat, LogTable, log_extension

LOG_FORMATS = get_args(LogFormat)


@pytest.mark.parametrize("namespace_count,row_count", [(1, 4), (4, 1), (3, 0)])
def test_iteration_follows_rows_instead_of_namespace_count(namespace_count, row_count):
    """Iterate over log rows independently of the number of namespaces."""
    log = LogTable([str(index) for index in range(namespace_count)])
    for index in range(row_count):
        log.append({"0": {"Value": index}})
    rows = list(log)
    assert len(rows) == row_count
    assert len(log) == row_count
    assert [row["0"]["Value"] for _, row in rows] == list(range(row_count))


def test_iteration_provides_empty_values_for_missing_namespaces():
    """Keep the row alignment when a namespace is not logged in some rows."""
    log = LogTable(["A", "B"])
    log.append({"A": {"Value": 1}})
    log.append({"B": {"Value": 2}})
    log.update({"B": {"Value": 3}}, 2)
    assert list(log) == [(0, {"A": {"Value": 1}, "B": {}}),
                         (1, {"A": {}, "B": {"Value": 2}}),
                         (2, {"A": {}, "B": {"Value": 3}})]
    assert len(log) == 3


def test_new_namespace_is_aligned_with_the_rows():
    """Leave the earlier rows empty when an appended record introduces a new namespace."""
    log = LogTable(["Session"])
    log.append({"Session": {"Round": 0}})
    log.append({"Session": {"Round": 1}, "Late": {"Value": 9}})
    assert log.namespaces == ["Session", "Late"]
    assert log.to_data_frame("Late")["Value"].isna().to_list() == [True, False]
    assert len(log) == 2


def test_update_new_namespace_targets_current_row():
    """Align a newly updated namespace with the current log row."""
    log = LogTable(["Session"])
    log.append({"Session": {"Round": 0}})
    log.append({"Session": {"Round": 1}})
    log.update({"Late": {"Value": 9}})
    assert log[0, "Late"] == {} and log[1, "Late"] == {"Value": 9}
    assert log.to_data_frame("Session")["Round"].to_list() == [0, 1]


def test_update_empty_log_creates_first_row():
    """Create the first row when updating an empty log."""
    log = LogTable()
    log.update({"Session": {"Round": 0}})
    assert list(log) == [(0, {"Session": {"Round": 0}})]


def test_all_documented_assignment_forms_preserve_other_cells():
    """Retain unrelated cell values across all supported assignment forms."""
    log = LogTable(["Session"])
    log.append({"Session": {"Value": 1, "Keep": 7}})
    log[0] = {"Session": {"Value": 2}}
    log[0, "Session"] = {"Value": 3}
    log[0, "Session", "Value"] = 4
    assert log[0, "Session"] == {"Value": 4, "Keep": 7}


def test_data_frame_is_refreshed_after_changes():
    """Provide the current values after the table is read and changed."""
    log = LogTable(["Session"])
    log.append({"Session": {"Value": 1}})
    assert log.to_data_frame("Session")["Value"].to_list() == [1]
    log[0, "Session", "Value"] = 2
    log.append({"Session": {"Value": 3}})
    assert log.to_data_frame("Session")["Value"].to_list() == [2, 3]


def test_whole_table_has_namespace_and_column_levels():
    """Provide (Namespace, Column) columns and RowIndex rows for the whole table."""
    log = LogTable(["Session", "Model"])
    log.append({"Session": {"Round": 0}, "Model": {"Round": .5}})
    frame = log.to_data_frame()
    assert list(frame.columns) == [("Session", "Round"), ("Model", "Round")]
    assert frame.columns.names == ["Namespace", "Column"] and frame.index.name == "RowIndex"
    assert frame["Model"]["Round"].to_list() == [.5]


def test_namespace_without_columns_provides_an_empty_frame():
    """Provide a frame with the rows but without any column for an empty or unknown namespace."""
    log = LogTable(["Session", "Empty"])
    log.append({"Session": {"Round": 0}})
    assert "Empty" in log and "Unknown" not in log
    for namespace in ["Empty", "Unknown"]:
        frame = log.to_data_frame(namespace)
        assert len(frame) == 1 and len(frame.columns) == 0


def test_merge_combines_namespaces_row_by_row_in_the_given_order():
    """Merge the columns of the namespaces with prefixes, keeping the same column names separate."""
    log = LogTable(["Session", "First", "Second"])
    log.append({"Session": {"Round": 0}, "First": {"RMSE": .1}, "Second": {"RMSE": .2}})
    log.append({"Session": {"Round": 1}, "Second": {"RMSE": .4}})
    merged = log.merge(["Second", "Session", "First", "Empty"])
    assert list(merged.columns) == ["Second.RMSE", "Session.Round", "First.RMSE"]
    assert merged["Second.RMSE"].to_list() == [.2, .4]
    assert merged["First.RMSE"].isna().to_list() == [False, True]
    assert list(log.merge(separator="/").columns) == ["Session/Round", "First/RMSE", "Second/RMSE"]


@pytest.mark.parametrize("key,value", [(0, 3), (0, UserDict({"Session": {"Value": 9}})),
                                      ((0, "Session"), 3), ((0, "Session"), [("Value", 9)])])
def test_row_assignment_requires_dictionary_values(key, value):
    """Require dictionaries for row assignments without changing existing cells."""
    log = LogTable(["Session"])
    log.append({"Session": {"Value": 1}})
    with pytest.raises(TypeError):
        log[key] = value
    assert log[0, "Session"] == {"Value": 1}


@pytest.mark.parametrize("log_format", LOG_FORMATS)
def test_round_trip_keeps_values_types_and_alignment(tmp_path, log_format):
    """Load the same values, types and row alignment in each log format."""
    log = LogTable(["Session", "Model", "Empty"])
    log.append({"Session": {"Round": 0, "Who": "A", "BidContent": Bid({"issue": "a"}), "Move": "-"},
                "Model": {"RMSE": .25, "Spearman": np.nan}})
    log.append({"Session": {"Round": 1, "Who": "B", "BidContent": Bid({"issue": "b"}), "Move": "Nice"}})
    log.update({"Mixed": {"Value": 3, "Code": "01"}})
    log.update({"Mixed": {"Value": "-"}}, 0)
    path = str(tmp_path / ("log" + log_extension(log_format)))
    log.save(path, log_format)

    loaded = LogTable.load(path, log_format)

    assert loaded.namespaces == ["Session", "Model", "Mixed"]  # Namespaces without any column are not saved
    assert len(loaded) == 2
    session = loaded.to_data_frame("Session")
    assert session["Round"].to_list() == [0, 1] and pd.api.types.is_integer_dtype(session["Round"])
    assert session["Who"].to_list() == ["A", "B"]
    assert session["BidContent"].to_list() == [str(Bid({"issue": "a"})), str(Bid({"issue": "b"}))]
    model = loaded.to_data_frame("Model")
    assert model["RMSE"].iloc[0] == .25 and model.isna().to_numpy().tolist() == [[False, True], [True, True]]
    mixed = loaded.to_data_frame("Mixed")
    assert mixed["Value"].to_list() == ["-", "3"]  # Texts and numbers in the same column are saved as texts
    assert mixed.loc[1, "Code"] == "01"  # Leading zeros are kept


@pytest.mark.parametrize("log_format", LOG_FORMATS)
def test_load_forces_the_given_column_types(tmp_path, log_format):
    """Keep numerical texts (e.g., domain names) as texts when their type is given."""
    log = LogTable(["TournamentResults"])
    for domain_name in ["5", "12"]:
        log.append({"TournamentResults": {"DomainName": domain_name}})
    path = str(tmp_path / ("results" + log_extension(log_format)))
    log.save(path, log_format)
    loaded = LogTable.load(path, log_format, dtype={"TournamentResults": {"DomainName": str}})
    assert loaded.to_data_frame("TournamentResults")["DomainName"].to_list() == ["5", "12"]


@pytest.mark.parametrize("log_format", LOG_FORMATS)
def test_empty_table_round_trip(tmp_path, log_format):
    """Save and load a table without any row."""
    path = str(tmp_path / ("empty" + log_extension(log_format)))
    LogTable(["TournamentResults"]).save(path, log_format)
    loaded = LogTable.load(path, log_format)
    assert len(loaded) == 0 and len(loaded.to_data_frame("TournamentResults").columns) == 0


@pytest.mark.parametrize("log_format", LOG_FORMATS)
def test_loaded_table_can_be_extended(tmp_path, log_format):
    """Append into a loaded table as the tournament does while continuing."""
    log = LogTable(["TournamentResults"])
    log.append({"TournamentResults": {"Round": 1}})
    path = str(tmp_path / ("results" + log_extension(log_format)))
    log.save(path, log_format)
    loaded = LogTable.load(path, log_format)
    loaded.append({"TournamentResults": {"Round": 2}, "Model": {"RMSE": .1}})
    assert loaded.to_data_frame("TournamentResults")["Round"].to_list() == [1, 2]
    assert loaded.namespaces == ["TournamentResults", "Model"]


@pytest.mark.parametrize("log_format, separator", [("CSV", ","), ("CSV-Semicolon", ";")])
def test_csv_formats_use_their_separators(tmp_path, log_format, separator):
    """Separate the columns by the separator of the format, and keep the cells containing a separator."""
    log = LogTable(["Session"])
    log.append({"Session": {"Who": "A", "BidContent": "a,b;c", "Utility": .5}})
    path = tmp_path / "log.csv"
    log.save(str(path), log_format)
    assert path.read_text(encoding="utf-8").splitlines()[1] == separator.join(["Who", "BidContent", "Utility"])
    row = LogTable.load(str(path), log_format).to_data_frame("Session").iloc[0]
    assert row["BidContent"] == "a,b;c" and row["Utility"] == .5


def test_unknown_log_format_is_rejected(tmp_path):
    """Reject an unknown log format instead of guessing it from the file extension."""
    with pytest.raises(ValueError):
        LogTable(["Session"]).save(str(tmp_path / "log.json"), "JSON")
    with pytest.raises(ValueError):
        log_extension("JSON")
