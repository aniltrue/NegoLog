# Test-first development of the core

## Which tests stay in the repository

Every change is tested (TDD), but only general tests stay: see *Permanent vs. temporary tests* in `AGENTS.md`
(criteria and the *Agreement* example).

## TDD cycle (new features and bug fixes)

1. **Red** - write one small test for the behaviour you want (or that reproduces the bug) and run only it:
   `python -m pytest -q tests/test_session.py::test_name`. It must **fail**, and fail for the expected reason (an
   assertion about the missing behaviour - not an import error or a typo). If it passes, it tests existing behaviour:
   fix the test first.
2. **Green** - make the smallest change in `nenv/` that passes the test. Do not refactor or add features on the way.
3. **Refactor** if needed, keeping the test green.
4. **Whole suite**: `python -m pytest -q tests`. Fix the code, not the test, unless the behaviour change is intended
   (below). Report every failure by name, also ones you did not cause.

Exploratory code written before the test may be kept as a draft, but the test still has to fail against the old code
before the change counts as done. A new feature is built as a sequence of such cycles, one behaviour at a time.

## Intended behaviour changes

Some tests pin exact outputs (e.g. `EXPECTED_HISTORY_WEIGHTS` in `tests/test_opponent_models.py`, session results of
the built-in agents). If a change is meant to change them: update the expected values deliberately, explain each in
the report and the CHANGELOG, and never paste the new code's output without checking that it is right (by hand, from
the paper or from the original implementation).

## Test map

| Code | Tests |
| --- | --- |
| `Session`, `SessionManager`, protocol, agent errors, time-based deadline, session replay | `test_session.py` |
| `Bid`, `Preference` (vectorized), `BidSpace`, Pareto / Nash / Kalai, domain metrics | `test_bid_space.py` |
| `domain_generator/` (template profiles, rejection sampling), domain previews and catalog | `test_domain_management.py` |
| `Tournament`, schedule, result directory | `test_tournament.py` |
| `nenv/utils/tournament_graphs.py`, drawing formats | `test_tournament_graphs.py` |
| `TournamentConfig` (YAML, class loading, CLI) | `test_tournament_config.py` |
| `PairingScheme/` | `test_pairing_scheme.py` |
| Parallel sessions (`n_worker`) | `test_parallel_sessions.py` |
| Continue / `--replay`, `SessionReplay` | `test_continue_and_replay.py` |
| `LogTable` | `test_log_table.py` |
| `AbstractLogger`, built-in loggers, metrics, statistics | `test_loggers.py` |
| `AbstractOpponentModel`, `EstimatedPreference`, built-in models | `test_opponent_models.py` |
| `AbstractAgent`, built-in agents | `test_agents.py` |
| Web UI (`app.py`) | `test_web.py` |
| Version and release date (`pyproject.toml`, `CHANGELOG.md`, `CITATION.cff`, README, `docs_src/`, `frontend/`) | `test_version.py` |

A change in a base class (`AbstractAgent`, `AbstractOpponentModel`, `AbstractLogger`) or in `Session` reaches every
built-in component: always run `test_agents.py`, `test_opponent_models.py` and `test_loggers.py` as well. Their
parametrized tests collect all built-in components automatically. A new module gets a new `tests/test_<module>.py`
with a one-line module docstring stating what it covers.

## Fixtures and conventions (`tests/conftest.py`)

- `seed` (autouse): `random` and `numpy.random` seeded with 23 - tests must not depend on the order they run in.
- `headless` (autouse): no result folders opened, fast SVG graphs. `no_graphs` (module): skips the logger graphs in
  tests that only compare logs.
- `make_preference(issues, issue_weights, reservation_bid=None)`: a `Preference` from a profile file, as agents read a
  real domain. Prefer it over real domains; use a small real domain (e.g. `NoNoise_S_OppMed_BalZero_2`) only for
  whole sessions.
- Write every result into `tmp_path`. A tournament deletes its `result_dir` first.
- Users add their own agents, models and loggers: assert that expected items are **included** (subsets), not that a
  list of components or columns is exactly equal.

## Writing a good test

- **Name the bug it catches.** Before writing the body, say which wrong change in `nenv/` would make it fail. If only
  a deliberate design decision (a constant, a message text) can make it fail, test the behaviour that depends on the
  decision instead.
- **Expected values come from outside the code under test**: literals, hand-calculated small cases, the paper, or the
  original implementation. Never compute the expectation with the same function or helper you are testing.
- **Real objects over mocks.** Use real `Preference`, `Bid`, `Session` objects on tiny domains. Mock only what is slow
  or external (drawing, opening folders), and never assert on the mock itself.
- **One behaviour per test**, with a name that states it (`test_replay_overwrites_the_existing_metrics`) and a
  one-line docstring.
- **Edge cases of negotiation**: first round (no received offer), deadline reached exactly, single-issue and single-bid
  domains, constant (all-equal) utilities, reservation value above some bids, `opponent_name=None` /
  `storage_dir=None`, empty logs, NaN metrics, parallel workers.
- **Mutation check** before finishing: mentally break the change (wrong comparison, off-by-one round, missing state
  reset, default return). At least one test should fail for each realistic break.
- Test helpers live in `tests/` (or `conftest.py`), never as test-only methods in `nenv/`.
