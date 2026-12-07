"""
    Helpful draw functions for loggers.
"""
import os
from typing import Union, List, Dict, Tuple

import matplotlib
matplotlib.use('Agg')  # Agg backend for file-based rendering

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import plotly.express as px
import plotly.graph_objects as go
import plotly
import seaborn as sb
import numpy as np
import pandas as pd

DRAWING_FORMAT: str = None

# Raster resolution of the PNG outputs (SVG is resolution independent)
PNG_DPI: int = 300

# Categorical palette; the slot order is chosen to keep neighbouring series distinguishable for colour-blind readers.
SERIES_COLORS: List[str] = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
# After every colour is used once, the next series repeat the colours with a different dash pattern.
LINE_STYLES_MATPLOTLIB: List[str] = ["-", "--", ":", "-."]
LINE_STYLES_PLOTLY: List[str] = ["solid", "dash", "dot", "dashdot"]

# Single-hue sequential ramp for heatmaps (light -> dark)
SEQUENTIAL_RAMP: List[str] = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
# Diverging ramp for the differences (negative -> zero -> positive)
DIVERGING_RAMP: List[str] = ["#8a3413", "#c9541f", "#f0a47f", "#f3f2ef", "#9ec5f4", "#3987e5", "#184f95"]

# Chart chrome
SURFACE_COLOR: str = "#fcfcfb"
MISSING_COLOR: str = "#f0efec"
TEXT_PRIMARY: str = "#0b0b0b"
TEXT_SECONDARY: str = "#52514e"
GRID_COLOR: str = "#e1e0d9"
AXIS_COLOR: str = "#c3c2b7"

MATPLOTLIB_STYLE: dict = {
    "figure.facecolor": SURFACE_COLOR,
    "axes.facecolor": SURFACE_COLOR,
    "savefig.facecolor": SURFACE_COLOR,
    "axes.edgecolor": AXIS_COLOR,
    "axes.labelcolor": TEXT_SECONDARY,
    "axes.titlecolor": TEXT_PRIMARY,
    "axes.titlesize": 15,
    "axes.titleweight": "bold",
    "axes.titlelocation": "left",
    "axes.titlepad": 14,
    "axes.labelsize": 12,
    "axes.labelpad": 8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": False,
    "grid.color": GRID_COLOR,
    "grid.linewidth": 0.8,
    "xtick.color": TEXT_SECONDARY,
    "ytick.color": TEXT_SECONDARY,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "legend.frameon": False,
    "legend.fontsize": 10,
    "lines.linewidth": 1.8,
    "lines.solid_capstyle": "round",
    "lines.solid_joinstyle": "round",
}


def set_drawing_format(drawing_format: str):
    """
        Change the *DRAWING_FORMAT* for the loggers

        **Possible Values**:
            - **matplotlib-PNG**: Utilizing *matplotlib* and saving as *png* image format
            - **matplotlib-SVG**: Utilizing *matplotlib* and saving as *svg* image format
            - **plotly**: Utilizing *plotly* and saving as interactive *html*

        :param drawing_format: New drawing format.
        :return: Nothing
    """

    assert drawing_format in ["matplotlib-PNG", "matplotlib-SVG", "plotly"], "Unknown drawing format"

    global DRAWING_FORMAT

    DRAWING_FORMAT = drawing_format
    os.environ['DRAWING_FORMAT'] = drawing_format


def series_style(index: int) -> Tuple[str, int]:
    """
        Colour and dash index of the *index*-th series. Colours are assigned in a fixed order; beyond the palette,
        the colours repeat with the next dash pattern so that every series stays distinguishable.

        :param index: Series index
        :return: Colour and dash index
    """
    return SERIES_COLORS[index % len(SERIES_COLORS)], (index // len(SERIES_COLORS)) % len(LINE_STYLES_MATPLOTLIB)


def plotly_layout(title: str, x_axis_name: str, y_axis_name: str) -> dict:
    """
        Common *plotly* layout of all graphs.
    """
    axis = {"showline": True, "linecolor": AXIS_COLOR, "ticks": "outside", "tickcolor": AXIS_COLOR,
            "tickfont": {"color": TEXT_SECONDARY}, "zeroline": False, "showgrid": False}

    return {
        "title": {"text": f"<b>{title}</b>", "x": 0.01, "xanchor": "left", "font": {"size": 18, "color": TEXT_PRIMARY}},
        "font": {"family": "system-ui, -apple-system, Segoe UI, sans-serif", "color": TEXT_SECONDARY, "size": 13},
        "paper_bgcolor": SURFACE_COLOR,
        "plot_bgcolor": SURFACE_COLOR,
        "xaxis": {**axis, "title": {"text": x_axis_name}},
        "yaxis": {**axis, "title": {"text": y_axis_name}},
        "hoverlabel": {"bgcolor": "white", "font": {"color": TEXT_PRIMARY}},
        "margin": {"l": 80, "r": 30, "t": 70, "b": 70},
    }


def _title_from_path(save_path: str) -> str:
    """
        Generate the graph title from the file name, e.g., *.../opponent_based_nash_distances* -> *Opponent Based Nash
        Distances*
    """
    file_name = os.path.basename(save_path).split(".")[0]

    return " ".join(word[:1].upper() + word[1:] for word in file_name.split("_"))  # Keeps the acronyms (e.g., RMSE)


def _value_range(data: np.ndarray, auto_scale: bool) -> Tuple[float, float]:
    """
        Colour scale range of the heatmap. Missing values (NaN) are ignored.
    """
    if not auto_scale or np.all(np.isnan(data)):
        return 0., 1.

    return float(np.nanmin(data)), float(np.nanmax(data))


def draw_heatmap_matplotlib(data: np.ndarray, labels_x: list, labels_y: list, save_path: str, x_axis_name: str, y_axis_name: str, title: str, fmt: str = ".2f", file_format: str = "png", **kwargs):
    data = np.array(data, dtype=np.float32)

    vmin, vmax = _value_range(data, kwargs.get("auto_scale", False))

    # Darker means higher; *reverse* is for metrics where lower is better.
    cmap = LinearSegmentedColormap.from_list("sequential", SEQUENTIAL_RAMP)
    if kwargs.get("reverse", False):
        cmap = cmap.reversed()

    # Figure size grows with the number of cells
    width = max(6., 0.95 * len(labels_x) + 3.)
    height = max(4., 0.6 * len(labels_y) + 2.)

    with plt.rc_context(MATPLOTLIB_STYLE):
        fig, ax = plt.subplots(figsize=(width, height))

        sb.heatmap(data=data, annot=True, fmt=fmt, xticklabels=labels_x, yticklabels=labels_y, vmin=vmin, vmax=vmax,
                   ax=ax, cmap=cmap, linewidths=2, linecolor=SURFACE_COLOR,
                   annot_kws={"fontsize": 10}, cbar_kws={"shrink": 0.8, "pad": 0.02})

        ax.set_facecolor(MISSING_COLOR)  # Missing cells
        ax.tick_params(length=0)
        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")
        ax.set_yticklabels(ax.get_yticklabels(), rotation=0)

        colorbar = ax.collections[0].colorbar
        colorbar.outline.set_visible(False)
        colorbar.ax.tick_params(length=0, labelsize=9)

        ax.set_title(title)
        ax.set_xlabel(x_axis_name)
        ax.set_ylabel(y_axis_name)

        fig.tight_layout()
        fig.savefig(save_path + "." + file_format, dpi=PNG_DPI)
        plt.close(fig)


def draw_heatmap_plotly(data: np.ndarray, labels_x: list, labels_y: list, save_path: str, x_axis_name: str, y_axis_name: str, title: str, fmt: str = ".2f", **kwargs):
    data = np.array(data, dtype=np.float32)

    zmin, zmax = _value_range(data, kwargs.get("auto_scale", False))

    # Identity must be None if it is squared
    if data.shape[0] == data.shape[1]:
        np.fill_diagonal(data, np.nan)

    # Generate annotation; missing cells (NaN) stay empty
    annotation = [["" if np.isnan(value) else ("{:" + fmt + "}").format(value) for value in row] for row in data]

    colorscale = [[i / (len(SEQUENTIAL_RAMP) - 1), color] for i, color in enumerate(SEQUENTIAL_RAMP)]

    fig = go.Figure(go.Heatmap(z=data, x=labels_x, y=labels_y, zmin=zmin, zmax=zmax, colorscale=colorscale,
                               reversescale=kwargs.get("reverse", False), xgap=2, ygap=2, hoverongaps=False,
                               text=annotation, texttemplate="%{text}",
                               hovertemplate=f"{y_axis_name}: %{{y}}<br>{x_axis_name}: %{{x}}<br>"
                                             f"Value: %{{z:{fmt}}}<extra></extra>",
                               colorbar={"outlinewidth": 0, "thickness": 14}))

    layout = plotly_layout(title, x_axis_name, y_axis_name)
    layout["plot_bgcolor"] = MISSING_COLOR  # Missing cells
    layout["xaxis"].update({"type": "category", "showline": False, "ticks": "", "tickangle": -45})
    # First row at the top, as in the matplotlib version
    layout["yaxis"].update({"type": "category", "showline": False, "ticks": "", "autorange": "reversed"})

    fig.update_layout(**layout)

    plotly.offline.plot(fig, filename=save_path + ".html", auto_open=False)


def draw_heatmap(data: Union[List[List[float]] | np.ndarray], labels_x: List[str], labels_y: List[str], save_path: str, x_axis_name: str, y_axis_name: str, fmt: str = ".2f", **kwargs):
    """
        This method draws a heatmap

        :param data: Data
        :param labels_x: List of x-axis labels
        :param labels_y: List of y-axis labels
        :param save_path: Save path
        :param x_axis_name: Label for x-axis
        :param y_axis_name: Label for y-axis
        :param fmt: Annotation format
        :param kwargs: Additional arguments
        :return: Nothing
    """
    title = _title_from_path(save_path)

    if isinstance(data, list):
        data = np.array(data, dtype=np.float32)

    if DRAWING_FORMAT == "plotly":
        draw_heatmap_plotly(data, labels_x, labels_y, save_path, x_axis_name, y_axis_name, title, fmt, **kwargs)
    elif DRAWING_FORMAT == "matplotlib-SVG":
        draw_heatmap_matplotlib(data, labels_x, labels_y, save_path, x_axis_name, y_axis_name, title, fmt, "svg", **kwargs)
    elif DRAWING_FORMAT == "matplotlib-PNG":
        draw_heatmap_matplotlib(data, labels_x, labels_y, save_path, x_axis_name, y_axis_name, title, fmt, "png",
                                **kwargs)
    else:
        raise Exception(f"Unknown drawing format: {DRAWING_FORMAT}")

    if "save_to_csv" not in kwargs or kwargs["save_to_csv"]:
        save_heatmap(data, labels_x, labels_y, save_path, x_axis_name, y_axis_name, title)


def draw_significance_heatmap_matplotlib(data: np.ndarray, annotation: List[List[str]], significant: np.ndarray, labels_x: list, labels_y: list, save_path: str, x_axis_name: str, y_axis_name: str, title: str, file_format: str = "png", reverse: bool = False, limit: Union[None, float] = None):
    # Symmetric colour scale around zero
    if limit is None:
        limit = float(np.nanmax(np.abs(data))) if not np.all(np.isnan(data)) else 1.
        limit = limit if limit > 0. else 1.

    # Blue means the row agent is better; *reverse* is for metrics where lower is better.
    cmap = LinearSegmentedColormap.from_list("diverging", DIVERGING_RAMP)
    if reverse:
        cmap = cmap.reversed()

    # Each cell has two lines: the difference and its confidence interval
    width = max(6., 1.5 * len(labels_x) + 3.)
    height = max(4., 0.8 * len(labels_y) + 2.)

    with plt.rc_context(MATPLOTLIB_STYLE):
        fig, ax = plt.subplots(figsize=(width, height))

        sb.heatmap(data=data, annot=False, xticklabels=labels_x, yticklabels=labels_y, vmin=-limit, vmax=limit,
                   ax=ax, cmap=cmap, linewidths=2, linecolor=SURFACE_COLOR, cbar_kws={"shrink": 0.8, "pad": 0.02})

        for i in range(data.shape[0]):
            for j in range(data.shape[1]):
                if np.isnan(data[i][j]):
                    continue

                color = "white" if abs(data[i][j]) / limit > 0.6 else TEXT_PRIMARY  # Readable on dark cells

                ax.text(j + 0.5, i + 0.5, annotation[i][j], ha="center", va="center", fontsize=8, color=color,
                        fontweight="bold" if significant[i][j] else "normal")

        ax.set_facecolor(MISSING_COLOR)  # Missing cells
        ax.tick_params(length=0)
        ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor")
        ax.set_yticklabels(ax.get_yticklabels(), rotation=0)

        colorbar = ax.collections[0].colorbar
        colorbar.outline.set_visible(False)
        colorbar.ax.tick_params(length=0, labelsize=9)

        ax.set_title(title)
        ax.set_xlabel(x_axis_name)
        ax.set_ylabel(y_axis_name)

        fig.tight_layout()
        fig.savefig(save_path + "." + file_format, dpi=PNG_DPI)
        plt.close(fig)


def draw_significance_heatmap_plotly(data: np.ndarray, annotation: List[List[str]], significant: np.ndarray, labels_x: list, labels_y: list, save_path: str, x_axis_name: str, y_axis_name: str, title: str, reverse: bool = False, limit: Union[None, float] = None):
    # Symmetric colour scale around zero
    if limit is None:
        limit = float(np.nanmax(np.abs(data))) if not np.all(np.isnan(data)) else 1.
        limit = limit if limit > 0. else 1.

    # Bold for the significant differences; missing cells (NaN) stay empty
    text = [["" if np.isnan(data[i][j]) else
             (f"<b>{annotation[i][j]}</b>" if significant[i][j] else annotation[i][j]).replace("\n", "<br>")
             for j in range(data.shape[1])] for i in range(data.shape[0])]

    colorscale = [[i / (len(DIVERGING_RAMP) - 1), color] for i, color in enumerate(DIVERGING_RAMP)]

    fig = go.Figure(go.Heatmap(z=data, x=labels_x, y=labels_y, zmin=-limit, zmax=limit, colorscale=colorscale,
                               reversescale=reverse, xgap=2, ygap=2, hoverongaps=False,
                               text=text, texttemplate="%{text}",
                               hovertemplate=f"{y_axis_name}: %{{y}}<br>{x_axis_name}: %{{x}}<br>"
                                             f"%{{text}}<extra></extra>",
                               colorbar={"outlinewidth": 0, "thickness": 14}))

    layout = plotly_layout(title, x_axis_name, y_axis_name)
    layout["plot_bgcolor"] = MISSING_COLOR  # Missing cells
    layout["xaxis"].update({"type": "category", "showline": False, "ticks": "", "tickangle": -45})
    # First row at the top, as in the matplotlib version
    layout["yaxis"].update({"type": "category", "showline": False, "ticks": "", "autorange": "reversed"})

    fig.update_layout(**layout)

    plotly.offline.plot(fig, filename=save_path + ".html", auto_open=False)


def draw_significance_heatmap(data: Union[List[List[float]] | np.ndarray], annotation: List[List[str]], significant: Union[List[List[bool]] | np.ndarray], labels_x: List[str], labels_y: List[str], save_path: str, x_axis_name: str, y_axis_name: str, reverse: bool = False, limit: Union[None, float] = None):
    """
        This method draws a heatmap of the differences with a diverging colour scale around zero. The significant
        differences are written in bold.

        :param data: Differences, NaN for missing cells
        :param annotation: Text of each cell. *\\n* separates the lines.
        :param significant: Whether the difference of each cell is significant
        :param labels_x: List of x-axis labels
        :param labels_y: List of y-axis labels
        :param save_path: Save path
        :param x_axis_name: Label for x-axis
        :param y_axis_name: Label for y-axis
        :param reverse: Whether lower is better
        :param limit: Limit of the colour scale (i.e., from *-limit* to *limit*). *Default None*: the maximum absolute
            difference
        :return: Nothing
    """
    title = _title_from_path(save_path)

    data = np.array(data, dtype=np.float64)
    significant = np.array(significant, dtype=bool)

    if DRAWING_FORMAT == "plotly":
        draw_significance_heatmap_plotly(data, annotation, significant, labels_x, labels_y, save_path, x_axis_name,
                                         y_axis_name, title, reverse, limit)
    elif DRAWING_FORMAT == "matplotlib-SVG":
        draw_significance_heatmap_matplotlib(data, annotation, significant, labels_x, labels_y, save_path,
                                             x_axis_name, y_axis_name, title, "svg", reverse, limit)
    elif DRAWING_FORMAT == "matplotlib-PNG":
        draw_significance_heatmap_matplotlib(data, annotation, significant, labels_x, labels_y, save_path,
                                             x_axis_name, y_axis_name, title, "png", reverse, limit)
    else:
        raise Exception(f"Unknown drawing format: {DRAWING_FORMAT}")


def save_heatmap(data: np.ndarray, labels_x: list, labels_y: list, save_path: str, x_axis_name: str, y_axis_name: str, title: str):
    save_path = save_path + ".csv"

    with open(save_path, "w") as f:
        f.write(title + ";\n\n")

        f.write(";" + x_axis_name + ";\n" + y_axis_name + ";")

        for j in range(len(labels_x)):
            f.write(str(labels_x[j]) + ";")

        f.write("\n")

        for i in range(data.shape[0]):
            f.write(str(labels_y[i]) + ";")

            for j in range(data.shape[1]):
                if data[i][j] is not None:
                    f.write(str(data[i][j]) + ";")
                else:
                    f.write(";")

            f.write("\n")


def draw_line_matplotlib(data: dict, save_path: str, x_axis_name: str, y_axis_name: str, title: str, file_format: str = "png"):
    with plt.rc_context(MATPLOTLIB_STYLE):
        fig, ax = plt.subplots(figsize=(11, 6))

        for i, (key, values) in enumerate(data.items()):
            color, dash = series_style(i)
            ax.plot(np.arange(len(values)), np.asarray(values, dtype=float), label=key, color=color,
                    linestyle=LINE_STYLES_MATPLOTLIB[dash])

        ax.grid(axis="y")
        ax.set_axisbelow(True)
        ax.margins(x=0.01)
        ax.tick_params(length=0, pad=6)

        ax.set_title(title)
        ax.set_xlabel(x_axis_name)
        ax.set_ylabel(y_axis_name)

        # Legend next to the plot, so that it never hides the lines
        ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.), borderaxespad=0., handlelength=2.5)

        fig.tight_layout()
        fig.savefig(save_path + "." + file_format, dpi=PNG_DPI)
        plt.close(fig)


def draw_line_plotly(data: dict, save_path: str, x_axis_name: str, y_axis_name: str, title: str):
    # Wide form: one column per series, the row index is the x-axis; shorter series are padded with NaN
    df = pd.DataFrame({key: pd.Series(np.asarray(values, dtype=float)) for key, values in data.items()})

    fig = px.line(df, labels={"index": x_axis_name, "value": y_axis_name, "variable": ""})

    for i, trace in enumerate(fig.data):
        color, dash = series_style(i)
        trace.update(line={"color": color, "width": 2, "dash": LINE_STYLES_PLOTLY[dash]},
                     hovertemplate="%{y:.4f}")

    layout = plotly_layout(title, x_axis_name, y_axis_name)
    layout["yaxis"].update({"showgrid": True, "gridcolor": GRID_COLOR})
    layout["hovermode"] = "x unified"
    layout["legend"] = {"title": {"text": ""}, "bgcolor": "rgba(0,0,0,0)"}

    fig.update_layout(**layout)

    plotly.offline.plot(fig, filename=save_path + ".html", auto_open=False)


def draw_line(data: Dict[str, Union[List[float], np.ndarray]], save_path: str, x_axis_name: str, y_axis_name: str, save_to_csv: bool = True):
    """
        This method draws a line graph

        :param data: Corresponding label-data dictionary
        :param save_path: File path to save
        :param x_axis_name: Label for x-axis
        :param y_axis_name: Label for y-axis
        :param save_to_csv: Whether save as a csv, or not
        :return: Nothing
    """
    title = _title_from_path(save_path)

    if DRAWING_FORMAT == "plotly":
        draw_line_plotly(data, save_path, x_axis_name, y_axis_name, title)
    elif DRAWING_FORMAT == "matplotlib-SVG":
        draw_line_matplotlib(data, save_path, x_axis_name, y_axis_name, title, "svg")
    elif DRAWING_FORMAT == "matplotlib-PNG":
        draw_line_matplotlib(data, save_path, x_axis_name, y_axis_name, title, "png")
    else:
        raise Exception(f"Unknown drawing format: {DRAWING_FORMAT}")

    if save_to_csv:
        save_line(data, save_path, x_axis_name, y_axis_name, title)


def save_line(data: dict, save_path: str, x_axis_name: str, y_axis_name: str, title: str):
    save_path = save_path + ".csv"

    with open(save_path, "w") as f:
        max_length = max([len(values) for values in data.values()])

        f.write(title + ";\n\n")

        f.write(x_axis_name + ";" + y_axis_name + ";\n" + x_axis_name + ";")

        key_list = list(data.keys())

        for key in key_list:
            f.write(str(key) + ";")

        f.write("\n")

        for i in range(max_length):
            f.write(str(i) + ";")

            for key in key_list:
                if len(data[key]) <= i:
                    f.write(";")
                else:
                    f.write(str(data[key][i]) + ";")

            f.write("\n")
