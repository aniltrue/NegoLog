# Testing an opponent model

Whether to write and run tests follows `AGENTS.md` ("Tests and graph after changes"): recommended, asked once, the
answer remembered. Accuracy evaluation (replay, metrics, statistics) is in `SKILL.md`; this page is about pytest
tests that check the model is correct.

Which tests stay in `tests/` and which are temporary (written, run and deleted): *Permanent vs. temporary tests* in
`AGENTS.md`.

## User model (own module)

Copy [../assets/test_opponent_model_template.py](../assets/test_opponent_model_template.py) to
`tests/test_<model>.py` and replace the import. It gives, without changes:

| Test | Catches |
| --- | --- |
| Estimate before any offer | missing uniform start, unnormalized initial weights |
| 60 updates with repeated offers, also in a single-bid domain | lost normalization, division by zero, NaN when nothing changes |
| Most offered values estimated as the best | a model that does not learn (frequency assumption - adapt it if yours differs) |
| Configured estimator in a real session | crashes in `update`, non-finite metrics against the real preference |

Set `MAX_NORMALIZED = False` if the model does not scale the best value of each issue to 1 (like COMB, Smith,
GeniusWeb). Then add a **fixed offer history** test with weights derived by hand or from the paper (the template has
a worked example for the template model) - this pins the model's update rule, which the generic tests do not.

## Built-in model (`opponent_models/`)

`tests/test_opponent_models.py` collects every concrete model automatically: normalization tests and the fixed
history test. A new built-in model **needs an entry in `EXPECTED_HISTORY_WEIGHTS`** (issue weights followed by value
weights after the offers `[0, 0, 2, 3, 1, 5]` of the `reference` fixture), otherwise the test fails with `KeyError`.
Derive the entry by hand or from the original implementation where possible; if you must take it from the model,
check it against the update rule and say so. Add model-specific tests next to the others
(`test_<model>_<behaviour>`); a change in `AbstractOpponentModel` or `EstimatedPreference` follows
`negolog-core`.

Run: `python -m pytest -q tests/test_<model>.py` or `tests/test_opponent_models.py`; for built-in models also
`tests/test_loggers.py` (estimator loggers run every model).
