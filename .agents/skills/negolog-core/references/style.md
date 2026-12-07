# Code, docstring and typing style

Follow the style of the existing `nenv/` code (e.g. `nenv/Agent.py`, `nenv/OpponentModel.py`, `nenv/Bid.py`,
`nenv/BidSpace.py`, `opponent_models/ClassicFrequencyOpponentModel.py`). When a file has a different style, follow
these files, not the deviating one.

## Classes and attributes

- Parameters and state are **type-annotated class attributes** with aligned `#:` comments (Sphinx reads them):

  ```python
  learning_coef: float = 0.2                      #: Learning coefficient to calculate the golden value
  value_counts: Dict[Issue, Dict[str, float]]     #: The number of observation for each value under each issue
  ```

- Private state of framework classes uses `__name` with a read-only `@property` when users should not change it.
- Abstract methods (`@abstractmethod`) have a docstring and end with `pass`.

## Docstrings (reST, rendered by Sphinx)

- `"""` on its own line; the text is indented 4 extra spaces (8 inside a method).
- Class: first paragraph `**Bold Title**:` followed by the indented description - it is also the Web UI tooltip, so
  it must stand alone. Citations as `[Author2013]_`, references at the end:
  `.. [Author2013] Full reference. <https://doi.org/...>`.
- `__init__` starts with `Constructor`. Parameters as `:param name: ...`; the result as `:return: ...`
  (`:return: Nothing` when nothing is returned). Optional details as `*Default ...*`, warnings as `.. warning::`.

```python
def get_bid_at(self, target_utility: float) -> Bid:  # nenv/Preference.py
    """
        This method returns the closest bid to provided target utility.

        :param target_utility: Target utility
        :return: The closest bid
    """
    return self.bids[self.__binary_search(target_utility)]
```

## Typing

- Annotate all arguments and returns of public methods. Use `typing`: `List`, `Dict`, `Tuple`, `Optional[X]` (not
  `X | None`; do not convert existing `Optional` / `Union`).
- Use the project's aliases where they exist (e.g. `LogRow`, `AgentClass`, `OpponentModelClass`, `LoggerClass`).

## Code

- Simple, readable code; blank lines between the logical blocks of a method.
- Float literals as `1.` / `0.`.
- Short inline comments after the code (two spaces + `#`) or a one-line comment above a block explaining *why*. No
  long justifications, no `# noqa` / pylint disables, no defensive validation beyond what the framework needs.
- Keep changes local: put the logic in the method where it belongs; no new module-level helpers, extra private
  helpers, caches or attributes when the logic fits in the existing method. Do not rewrite working code (e.g. the numba
  code of `domain_generator`) beyond the task.
- Re-implementations of published components follow the paper first, then the authors' code; do not comment on the
  paper's assumptions.

## Tests

Test files follow the same style, with a one-line module docstring and a one-line docstring per test; names state
the behaviour (`test_<what>_<expected behaviour>`). Details: [testing.md](testing.md).
