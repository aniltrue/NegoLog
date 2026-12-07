# Data analysis, file formats and graph formats

Installed with NegoLog (`requirements.txt`): pandas, numpy, scipy, scikit-learn, pyarrow (Parquet), openpyxl
(Excel), matplotlib, seaborn, plotly. Do not add other dependencies for a logger.

## Which file format

| Data | Format | Why |
| --- | --- | --- |
| Small summary tables people open (per agent / estimator / domain; up to ~10k rows), several tables together | **Excel** (`.xlsx`, a sheet per table) | opens directly, sheets; slow to write, max 1,048,576 rows, sheet names max 31 chars |
| Medium tables (~10k to ~1M rows) that people want to open, filter or diff; input of other tools | **CSV** | plain text, any tool; types are lost (bids become strings), large files are slow in Excel |
| Large data or data collection for training (per-offer datasets, many sessions, > ~1M rows), read again by code | **Parquet** (`log_format: Parquet` for the session logs; below) | typed, compressed, fast; read file by file; not human readable (open with pandas) |
| Arbitrary Python objects between session callbacks and `on_tournament_end` | `save_session_data` (pickle) | internal only, not an output format |

- Several outputs from one logger: summary in Excel, the underlying rows in CSV or Parquet.
- CSV for people whose Excel uses a comma decimal separator (e.g. Turkish, German locales): `sep=";"`, as the
  `CSV-Semicolon` log format does.
- The session and tournament logs follow the configured `log_format` (`CSV`, `CSV-Semicolon`, `Parquet`, `Excel`);
  you never choose it in a logger. Large tournaments: recommend `log_format: Parquet` (fastest), small ones:
  `Excel` (a sheet per namespace) or `CSV`.
- When the size is not known in advance (datasets), make the format a class attribute
  (`file_format: str = "parquet"  #: ...`) so a subclass can change it.
- Read NegoLog logs with `LogTable.load(path, log_format)` (two header levels: namespace, column), not with a bare
  `pd.read_csv`.

## Large datasets (do not load everything at once)

Per-offer data of large tournaments reaches tens of millions of rows; gathering it in one DataFrame (a logger's
`on_tournament_end`, or a training script) runs out of RAM. Do not write a dataset logger for this.

- **The session logs are the dataset**: one file per session, written anyway. Run with `log_format: Parquet`
  (typed, compressed, fast) and add the per-offer features with built-in loggers - e.g. one estimator +
  `EstimatedUtilityLogger` (estimated opponent utilities), `MoveAnalyzeLogger` (moves).
- **Read them one by one**, keep only what you need from each, then drop it:

  ```python
  results = LogTable.load(os.path.join(run, "results.parquet"), "Parquet").to_data_frame("TournamentResults")
  for row in results.to_dict("records"):
      log = LogTable.load(os.path.join(run, "sessions", os.path.basename(row["FilePath"])), "Parquet")
      offers = log.to_data_frame("Session")                               # Round, Time, Who, Action, utilities, BidContent
      estimates = log.to_data_frame("Classic Frequency Opponent Model")   # EstimatedAgent{A,B}Utility, ...
      ...  # build features for this session, append the (small) result or write it out
  ```

- The tournament log is small (one row per session): filter sessions there first (domain, opponent, `Result`) and
  split train/test by domain / opponent before reading session files.
- Small types for what you keep: `float32` for utilities and times, `category` for names.
- Train with incremental learners (`partial_fit` in scikit-learn, PyTorch `IterableDataset`) over the session files.
- Only for small data: `assets/dataset_logger_template.py` (single `offer_dataset.parquet`).

## Which graph format

The tournament's `drawing_format` decides for `draw_line` / `draw_heatmap`; for your own matplotlib graphs follow it
(`tournament_graphs.DRAWING_FORMAT`).

| Need | Format |
| --- | --- |
| Default, reports, slides, README, many graphs, scatter plots with many points | **PNG** (`matplotlib-PNG`, 300 DPI) |
| Papers (LaTeX), posters, editing in Inkscape / Illustrator - lines, bars, heatmaps | **SVG** (`matplotlib-SVG`; vector; convert to PDF for LaTeX, or `savefig(..., ".pdf")`) |
| Interactive exploration: hover values, zoom, toggle agents (many agents, long curves) | **plotly** (`.html`, opens in a browser; each file embeds plotly.js, a few MB; not for papers) |
| JPG | do not use: lossy, blurs lines and text; only for photos |

- SVG with tens of thousands of points (scatter of all offers) becomes huge and slow: use PNG there.
- **Always keep the data of a graph** so it can be re-drawn without re-running the tournament: `draw_line` /
  `draw_heatmap` write `<save_path>.csv` by default (`save_to_csv=True`); for custom graphs write the plotted
  DataFrame next to the image (`<name>.csv`).
- Graphs are drawn only in `on_tournament_end` (main process), never per session.

## pandas idioms for tournament logs

```python
results = tournament_logs.to_data_frame("TournamentResults")

# Agent perspective: every session counts once for AgentA and once for AgentB
side_a = pd.DataFrame({"Agent": results["AgentA"], "Opponent": results["AgentB"], "DomainName": results["DomainName"],
                       "Utility": results["AgentAUtility"], "OpponentUtility": results["AgentBUtility"]})
side_b = pd.DataFrame({"Agent": results["AgentB"], "Opponent": results["AgentA"], "DomainName": results["DomainName"],
                       "Utility": results["AgentBUtility"], "OpponentUtility": results["AgentAUtility"]})
per_agent = pd.concat([side_a, side_b], ignore_index=True)

per_agent.groupby("Agent")["Utility"].agg(["mean", "median", "std", "count"])          # summary table
per_agent.pivot_table(index="Agent", columns="Opponent", values="Utility", aggfunc="mean")   # heatmap matrix

agreements = results.loc[results["Result"].eq("Agreement")]              # also: Failure, Error, TimedOut
results["TimeBin"] = pd.cut(results["Time"], bins=10, labels=False)       # binning over time
results["DomainName"].astype(str)                                         # domain names like "01" stay strings
```

- Filter `Action == "Offer"` in session logs; the last row may be the `Accept`.
- Report `count` with every mean; keep sessions with `Error` / `TimedOut` visible (separate sheet or column) instead
  of silently dropping them, as `TournamentSummaryLogger` does.
- Columns of other loggers may be missing (no estimators, no offer): `.reindex(columns=[...])`, `"Ns" in logs`.

## scipy for statistics

```python
from scipy.stats import spearmanr, kendalltau, pearsonr, wilcoxon, mannwhitneyu

rho, p = spearmanr(x, y)        # monotonic relation (ranks); robust to skew, as DomainCorrelationLogger
```

- Comparing **agents or opponent models**: use (or subclass) `StatisticalTestLogger` /
  `EstimatorStatisticalTestLogger` - sessions sharing a domain or an opponent are dependent, so plain paired tests
  (t-test, Wilcoxon) over sessions report too many significant differences.
- Correlation with domain properties: one value per domain (average first), as `DomainCorrelationLogger`.
- Constant inputs give `NaN` (with a warning) - check `len(set(x)) > 1` or keep the `NaN` and report it.
- Several tests at once: correct the p-values (Holm), and fix the reference agent before looking at the results.

## scikit-learn for learned metrics and datasets

```python
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.metrics import mean_squared_error, accuracy_score, f1_score, confusion_matrix

splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
train_idx, test_idx = next(splitter.split(data, groups=data["DomainName"]))   # never split offers of one session
```

- Split by domain (or opponent), never by offer or session: offers of one session are strongly correlated.
- Fit scalers and encoders on the training part only (`Pipeline`); set `random_state` from the tournament seed.
- Classification metrics as in `EstimatedMoveLogger` (accuracy, F1, confusion matrix with `draw_heatmap`).
- Training a model inside a logger slows the tournament: collect the data with a logger, train in a separate script.
