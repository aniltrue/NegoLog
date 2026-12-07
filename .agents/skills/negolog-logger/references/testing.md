# Testing a logger

Whether to write and run tests follows `AGENTS.md` ("Tests and graph after changes"): recommended, asked once, the
answer remembered. The `quick_run.py --n-worker 2` check of `SKILL.md` is always required; this page is about pytest
tests that stay in the repository.

Which tests stay in `tests/` and which are temporary (written, run and deleted): *Permanent vs. temporary tests* in
`AGENTS.md`.

## User logger (own module)

Copy [../assets/test_logger_template.py](../assets/test_logger_template.py) to `tests/test_<logger>.py`, replace the
import and set `NAMESPACE`, `COLUMNS`, `OUTPUT_FILE`. The sessions run for real, and `on_tournament_end` is called on
a **new** logger instance - as in a parallel tournament - so it gives, without changes:

| Test | Catches |
| --- | --- |
| Sessions with the logger, columns of its namespace (subset) | crashes in callbacks, missing or non-finite columns |
| Output file written by a fresh instance | data kept in `self` between session callbacks and `on_tournament_end` |
| Sessions replayed from their logs, same numeric columns | reading agent state (wrong values or errors with `replay: true`) |
| Content check (written for the dataset template - replace it) | state not reset per session, lost or repeated rows |

For [../assets/metric_logger_template.py](../assets/metric_logger_template.py): `NAMESPACE = "Concession"`,
`COLUMNS = {"ConcessionA", "ConcessionB"}`, `OUTPUT_FILE = "concession/concession_summary.xlsx"`, and replace the
dataset content check. In `tests/`, the `headless` fixture of `tests/conftest.py` sets the drawing format (SVG);
outside `tests/` call `nenv.utils.set_drawing_format("matplotlib-PNG")` first, or `draw_line` raises
`Unknown drawing format`. A logger that is documented as not replay-safe deletes the replay test.

Content checks of your own logger: compute the expected values by hand from the session rows (e.g. utilities,
`NumOffer`, `Result` of `row["TournamentResults"]`), not with the logger's own helpers. Also cover a failed session
(`HardHeaded` vs. a tough opponent with a short deadline) and empty or NaN metrics if the logger reads other loggers.

## Faster unit tests without sessions

`tests/test_loggers.py` shows the pattern: a `SimpleNamespace` session (`agentA` / `agentB` with `preference`,
`estimators`, `last_received_bids`; `round`), a `tournament(...)` helper that builds the `LogTable`, and the
`no_graphs` fixture of `tests/conftest.py` to skip drawing. Use it for metric calculations and statistics with
hand-made inputs.

## Built-in logger (`nenv/logger/`)

Built-in loggers are part of the core: follow `negolog-core` (test first, `tests/test_loggers.py`, whole suite,
graph rebuild). Assert columns as subsets, so users' additional loggers do not break the tests.
