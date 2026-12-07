# Testing an agent

Whether to write and run tests follows `AGENTS.md` ("Tests and graph after changes"): recommended, asked once, the
answer remembered. The smoke test of the workflow (`quick_run.py`) is always required; this page is about pytest
tests that stay in the repository.

Which tests stay in `tests/` and which are temporary (written, run and deleted): *Permanent vs. temporary tests* in
`AGENTS.md`.

## User agent (own module)

Copy [../assets/test_agent_template.py](../assets/test_agent_template.py) to `tests/test_<agent>.py` and replace the
import. It gives, without changes:

| Test | Catches |
| --- | --- |
| Session against Boulware, Conceder, HardHeaded, MiCRO, starting first and second | `Error` / `TimedOut`, crashes on hardliners or tit-for-tat |
| Two sessions with `storage_dir` and the opponent name | broken saving / loading of learning data |
| `act(0)` before any offer | accepting in the first turn, returning `None` |
| `act(t)` for t = 0 ... 1 without the opponent name | partial or invalid bids, offers below the reservation value |
| The worst bid received at every t | accepting below the reservation value |

Then add **behaviour tests** of the strategy itself, with expectations derived by hand, from the paper or from the
original code (never by copying the agent's output):

- target utility at a few times (start, middle, deadline) and its floor at the reservation value;
- acceptance at the boundary (offer just above / just below the threshold, before / after the end-game time);
- bid selection with a known opponent model state (e.g. the opponent-best bid among iso-utility bids);
- learning: what is saved after a session and how the next session uses it (`make_agent(..., storage_dir=...)`).

Use the tiny `preference` fixture (nine bids, reservation 0.5) or `make_preference` for special cases (single issue,
all-equal utilities). Randomness is seeded by `tests/conftest.py`; private generators seeded from `random` (see `SKILL.md`, "Randomness")
follow it, too.

## Built-in agent (`agents/`)

`tests/test_agents.py` collects every agent in `agents/__init__.py` and runs a real session and a learning session
for it automatically. Add the agent's behaviour tests there (one block per agent, named
`test_<agent>_<behaviour>`), with the expected values from the paper / original implementation. Update related tests
in the same step as an agent fix. A change that also touches `nenv/` follows `negolog-core`.

Run: `python -m pytest -q tests/test_<agent>.py` (or `-k <agent>` in `test_agents.py`), then the whole suite for
built-in agents.
