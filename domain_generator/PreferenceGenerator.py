import math
from string import ascii_uppercase
from typing import Dict, List, Literal, Optional, Tuple, Union

import numpy as np

import nenv


def get_name(key: Literal['Issue', 'Value'], index: int) -> str:
    """
        The name of the issue or value with the given index: *A*, *B*, ..., *Z*, *AA*, *AB*, ... after the key (e.g.,
        *IssueA*, *ValueAB*).

        :param key: *Issue* or *Value*
        :param index: Index, starting from 0
        :return: Name
    """
    if index < 0:
        raise ValueError("Index must be non-negative.")

    name = ""

    while True:
        index, remainder = divmod(index, len(ascii_uppercase))
        name = ascii_uppercase[remainder] + name

        if index == 0:
            break

        index -= 1

    return key + name


def get_n_digit_float(value: float, n: int = 2) -> float:
    """
        Round the value to *n* decimal places.

        :param value: Value
        :param n: Decimal places. *Default*: 2
        :return: Rounded value
    """
    return round(float(value), n)


def normalize(issue_weights: Dict[str, float], issues: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    """
        Normalize the profile in place: the value utilities of each issue are divided by their maximum (or shifted and
        scaled into [0, 1] if there is a negative utility), and the issue weights are rounded to hundredths summing to
        1 (the largest remainder method).

        :param issue_weights: Issue weights as IssueName - Weight pairs
        :param issues: Value utilities as IssueName - (ValueName - Utility) pairs, normalized in place
        :return: Normalized issue weights
    """
    issue_weights_sum = sum(issue_weights.values())

    for issue_name, values in issues.items():
        issue_weights[issue_name] = round(issue_weights[issue_name] / issue_weights_sum, 2)

        value_max = max(values.values())
        value_min = min(values.values())

        if value_max == value_min:
            value_max = 1.
            value_min = 0.

        if value_min < 0:  # Value weights cannot be negative
            for value_name in values.keys():
                values[value_name] = (values[value_name] - value_min) / (value_max - value_min)
        else:
            for value_name in values.keys():
                values[value_name] /= value_max

        for value_name in values:
            values[value_name] = round(values[value_name], 2)

    # Allocate 100 hundredths, so that the issue weights sum to 1
    total = sum(issue_weights.values())
    scaled = {issue: weight * 100 / total for issue, weight in issue_weights.items()}
    units = {issue: math.floor(weight) for issue, weight in scaled.items()}
    remaining = 100 - sum(units.values())
    order = sorted(units, key=lambda issue: scaled[issue] - units[issue], reverse=True)

    for issue_name in order[:remaining]:
        units[issue_name] += 1

    return {issue: count / 100 for issue, count in units.items()}


def generate_profile(issues_values: List[int],
                     inverse: bool = False,
                     value_boost: float = 0.,
                     min_utility: Optional[float] = None,
                     max_utility: Optional[float] = None,
                     has_randomness: bool = True,
                     rng: Union[None, np.random.Generator] = None) -> nenv.EditablePreference:
    """
        Generate a profile from the template with random noise. In the template, the i-th issue weight is *i + 1* and
        the j-th value utility of an issue is *j + 1*; the inverse template is in the opposite order. With randomness,
        a standard Gaussian noise is added to each weight and utility (a nonpositive issue weight is drawn again). The
        value boost is added to the value utilities of the (not inverse) template. Then, the profile is normalized
        (see *normalize*). If both *min_utility* and *max_utility* are given, the value utilities of each issue are
        rescaled into [min_utility, max_utility].

        :param issues_values: Number of values of each issue
        :param inverse: Use the inverse template. *Default*: False
        :param value_boost: Value boost. *Default*: 0
        :param min_utility: Minimum value utility, or None for no rescaling
        :param max_utility: Maximum value utility, or None for no rescaling
        :param has_randomness: Add noise. *Default*: True
        :param rng: Random generator. *Default*: A new generator without seed
        :return: Profile without the bids (see *EditablePreference*)
    """
    rng = np.random.default_rng() if rng is None else rng

    value_diff_a, value_diff_b = 1., 1.
    randomness = 1. if has_randomness else 0.

    issue_weights, issues = {}, {}

    def issue_weight(i: int) -> float:
        if not inverse:
            return get_n_digit_float(i + 1 + rng.normal(0., 1.) * randomness)

        return get_n_digit_float(len(issues_values) - i + rng.normal(0., 1.) * randomness)

    for i, values in enumerate(issues_values):
        issue_name = get_name("Issue", i)

        issue_weights[issue_name] = issue_weight(i)

        # Issue weights cannot be negative
        while issue_weights[issue_name] <= 0:
            issue_weights[issue_name] = issue_weight(i)

        issues[issue_name] = {}

        for j in range(values):
            value_name = get_name("Value", j)

            if not inverse:
                issues[issue_name][value_name] = get_n_digit_float(
                    j * value_diff_a + 1 + rng.normal(0., 1.) * value_diff_a * randomness) + value_boost
            else:
                issues[issue_name][value_name] = get_n_digit_float(
                    values - j * value_diff_b + rng.normal(0., 1.) * value_diff_b * randomness)

    issue_weights = normalize(issue_weights, issues)

    if min_utility is not None and max_utility is not None:
        for issue_name in issues:
            value_min, value_max = min(issues[issue_name].values()), max(issues[issue_name].values())

            if value_max == value_min:
                value_max = 1.
                value_min = 0.

            for value_name in issues[issue_name]:
                value = issues[issue_name][value_name]
                # Make range [0, 1]
                value = (value - value_min) / (value_max - value_min)
                # Scale
                value = value * (max_utility - min_utility) + min_utility

                issues[issue_name][value_name] = get_n_digit_float(value)

    return nenv.EditablePreference(issue_weights, issues, generate_bids=False)
