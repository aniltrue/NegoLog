"""Shared fixtures of the tests."""
import importlib
import itertools
import json
import random

import numpy as np
import pytest

import nenv


@pytest.fixture(scope="session", autouse=True)
def headless():
    """Do not open the result folders and draw the graphs in a fast format during the tests."""
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(importlib.import_module("nenv.Tournament"), "open_folder", lambda path: None)
        monkeypatch.setattr(importlib.import_module("nenv.utils.tournament_graphs"), "DRAWING_FORMAT",
                            "matplotlib-SVG")
        monkeypatch.setenv("DRAWING_FORMAT", "matplotlib-SVG")  # UtilityDistributionLogger reads the environment

        yield


@pytest.fixture(scope="module")
def no_graphs():
    """Skip the graphs of the loggers in the tests which only compare the logs, since drawing takes most of the time."""
    with pytest.MonkeyPatch.context() as monkeypatch:
        for module, function in [("EstimatorMetricLogger", "draw_line"), ("EstimatedMoveLogger", "draw_heatmap"),
                                 ("FinalGraphsLogger", "draw_heatmap"),
                                 ("StatisticalTestLogger", "draw_significance_heatmap"),
                                 ("DomainCorrelationLogger", "draw_significance_heatmap")]:
            monkeypatch.setattr(importlib.import_module("nenv.logger." + module), function,
                                lambda *args, **kwargs: None)

        yield


@pytest.fixture(autouse=True)
def seed():
    """Seed the random generators, so the result of a test does not depend on the other tests."""
    random.seed(23)
    np.random.seed(23)


@pytest.fixture
def make_preference(tmp_path):
    """Create a preference from the given issues via a profile file, as the agents read in a real domain."""
    counter = itertools.count()

    def make(issues: dict, issue_weights: dict, reservation_bid: dict = None) -> nenv.Preference:
        path = tmp_path / f"profile{next(counter)}.json"
        path.write_text(json.dumps({"reservationBid": reservation_bid, "issueWeights": issue_weights,
                                    "issues": issues}))

        return nenv.Preference(str(path))

    return make
