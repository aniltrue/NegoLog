"""Every drawing format must render heatmaps and line graphs with the pinned plotting libraries."""
import os

import numpy as np
import pytest

from nenv.utils import tournament_graphs


@pytest.fixture
def drawing_format(monkeypatch):
    """Change the drawing format only during the test, also in the environment."""
    monkeypatch.setattr(tournament_graphs, "DRAWING_FORMAT", tournament_graphs.DRAWING_FORMAT)
    monkeypatch.setenv("DRAWING_FORMAT", os.environ.get("DRAWING_FORMAT", ""))

    return tournament_graphs.set_drawing_format


@pytest.mark.parametrize("name, extension", [("plotly", "html"), ("matplotlib-SVG", "svg")])
def test_heatmap_renders_in_each_format(drawing_format, tmp_path, name, extension):
    """Save the heatmap in the drawing format, and its data as a CSV file."""
    drawing_format(name)
    data = np.array([[0.5, 0.25, np.nan], [0.75, np.nan, 0.1], [0.2, 0.4, 0.9]])
    path = (tmp_path / "agent_utility").as_posix()

    tournament_graphs.draw_heatmap(data, ["A", "B", "C"], ["A", "B", "C"], path, "Opponent", "Agent", auto_scale=True)

    assert (tmp_path / f"agent_utility.{extension}").stat().st_size > 0
    assert (tmp_path / "agent_utility.csv").exists()


def test_plotly_heatmap_annotates_values_and_blanks_missing_and_diagonal_cells(monkeypatch, tmp_path):
    """Annotate the values, and leave the missing values and the diagonal of a square heatmap blank."""
    figures = []
    monkeypatch.setattr(tournament_graphs.plotly.offline, "plot", lambda fig, **_: figures.append(fig))
    data = np.array([[0.5, np.nan], [0.25, 0.75]], dtype=np.float32)

    tournament_graphs.draw_heatmap_plotly(data, ["X", "Y"], ["A", "B"], str(tmp_path / "square"),
                                          "Opponent", "Agent", "Square", ".2f")

    heatmap = figures[0].data[0]

    assert [list(row) for row in heatmap.text] == [["", ""], ["0.25", ""]]
    assert heatmap.texttemplate == "%{text}"


@pytest.mark.parametrize("name, extension", [("plotly", "html"), ("matplotlib-SVG", "svg")])
def test_line_graph_renders_series_of_different_lengths(drawing_format, tmp_path, name, extension):
    """Draw the series of different lengths into the same graph."""
    drawing_format(name)
    data = {"Bayesian": [0.4, 0.3, 0.2], "Frequency": np.array([0.5, 0.35])}
    path = (tmp_path / "estimator_rmse").as_posix()

    tournament_graphs.draw_line(data, path, "Rounds", "RMSE")

    assert (tmp_path / f"estimator_rmse.{extension}").stat().st_size > 0


@pytest.mark.parametrize("name, extension", [("plotly", "html"), ("matplotlib-SVG", "svg")])
def test_significance_heatmap_renders_in_each_format(drawing_format, tmp_path, name, extension):
    """Save the significance heatmap with its annotations in the drawing format."""
    drawing_format(name)
    data = np.array([[np.nan, .2], [-.2, np.nan]])
    annotation = [["", "+0.200\n[+0.100, +0.300]"], ["-0.200\n[-0.300, -0.100]", ""]]

    tournament_graphs.draw_significance_heatmap(data, annotation, [[False, True], [True, False]], ["A", "B"],
                                                ["A", "B"], (tmp_path / "individual_utility").as_posix(), "Opponent",
                                                "Agent")

    assert (tmp_path / f"individual_utility.{extension}").stat().st_size > 0


def test_plotly_significance_heatmap_bolds_only_the_significant_cells(monkeypatch, tmp_path):
    """Bold the annotations of the significant cells, and break the lines for HTML."""
    figures = []
    monkeypatch.setattr(tournament_graphs.plotly.offline, "plot", lambda fig, **_: figures.append(fig))
    data = np.array([[np.nan, .2, .01], [-.2, np.nan, np.nan], [-.01, np.nan, np.nan]])
    annotation = [["", "a\nb", "c"], ["d", "", ""], ["e", "", ""]]
    significant = np.array([[False, True, False], [True, False, False], [False, False, False]])

    tournament_graphs.draw_significance_heatmap_plotly(data, annotation, significant, ["A", "B", "C"],
                                                       ["A", "B", "C"], str(tmp_path / "metric"), "Opponent",
                                                       "Agent", "Metric")

    assert [list(row) for row in figures[0].data[0].text] == [["", "<b>a<br>b</b>", "c"], ["<b>d</b>", "", ""],
                                                              ["e", "", ""]]
