from typing import Literal
from nenv.Preference import Preference
from nenv.EditablePreference import EditablePreference


class EstimatedPreference(EditablePreference):
    """
        Opponent Models (i.e., Estimators) generate EstimatedPreference object which is an *EditablePreference* created
        from a reference preference (i.e., the domain). Therefore, the Issue and Value weights can be changed.

        **Initiation Modes**:
            - **Uniform** (default): Each issue weight is ``1 / number_of_issues`` and all value weights are ``1.0``. The reference preference only provides the domain information.

            - **Opposite**: The weights are the inverse of the reference preference (i.e., ``1 - weight``). It assumes
              that the opponent has the opposite preferences.

            - **Same**: The weights are the same as the reference preference. If the opponent's real preferences are
              given as the reference, it represents a perfect estimation.

            *Opposite* and *Same* modes are intended for testing purposes (e.g., as baselines), not for the opponent models.
    """
    def __init__(self, reference: Preference, initiation_mode: Literal['Uniform', 'Opposite', 'Same'] = 'Uniform'):
        """
            Constructor

            :param reference: Reference Preference to get domain information.
            :param initiation_mode: Initial weights: *Uniform* (default), *Opposite* or *Same*
        """
        if initiation_mode not in ('Uniform', 'Opposite', 'Same'):
            raise ValueError("Unknown initiation mode: %s" % initiation_mode)

        issue_weights = {}
        issues = {}

        for issue in reference.issues:
            if initiation_mode == 'Uniform':
                issue_weights[issue.name] = 1. / len(reference.issues)
                issues[issue.name] = {value: 1. for value in issue.values}
            elif initiation_mode == 'Opposite':
                issue_weights[issue.name] = 1. - reference.issue_weights[issue]
                issues[issue.name] = {value: 1. - reference.value_weights[issue][value] for value in issue.values}
            else:
                issue_weights[issue.name] = reference.issue_weights[issue]
                issues[issue.name] = {value: reference.value_weights[issue][value] for value in issue.values}

        super().__init__(issue_weights, issues, reference.reservation_bid, generate_bids=False)

        self.profile_json_path = reference.profile_json_path

    def __copy__(self):
        """
            A copy of this object. The weights are copied as they are (i.e., without normalization); the domain
            information (i.e., the issues, the bids and the vectorized bids) is shared since it does not change.
            Therefore, the utilities of the bids are not updated.

            :return: Copy of EstimatedPreference object
        """
        preference = EstimatedPreference.__new__(EstimatedPreference)

        preference.profile_json_path = self.profile_json_path
        preference._reservation_bid = self._reservation_bid

        # Copy the weights
        preference._issue_weights = self._issue_weights.copy()
        preference._value_weights = {issue: values.copy() for issue, values in self._value_weights.items()}
        preference._weight_vector = None

        # Share the domain information
        preference._issues = self._issues
        preference._bids = self._bids
        preference._columns = self._columns
        preference._vectorized_bids = self._vectorized_bids

        return preference

    def normalize(self):
        """
            This method normalize the Issue and Value weights.

            * Sum of Issue weights must be **1.0**

            * Value weights are normalized by the maximum value weight under each issue, i.e., they are in **[0.0-1.0]** range

            :return: Nothing
        """
        super().normalize()

        for issue in self.issues:
            max_val = max(self._value_weights[issue].values())

            for value in issue.values:
                if max_val == 0:
                    self._value_weights[issue][value] = 1.
                else:
                    self._value_weights[issue][value] /= max_val
