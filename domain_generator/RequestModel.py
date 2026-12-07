from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .CatalogManager import CatalogManager


class RequestModel(BaseModel):
    """
        **Domain request**:
            Constraints of a randomly generated domain (see *generate_random_domain*): the ranges of its number of
            issues, number of values of each issue, size, opposition and balance score, its value utility range,
            reservation values and the generation settings. The field
            aliases are the keys of the Web UI, the API and the domain bundles. Unknown keys are refused.
    """
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(None, alias="DomainName", description="Domain name.")
    namespace: Optional[str] = Field(None, alias="Namespace",
                                     description="Namespace of the domain, i.e., domains/<namespace>/domain<name>. Its "
                                                 "levels are separated by '/' (e.g., 'A/B'). None for no namespace.")
    description: Optional[str] = Field(None, alias="Description", description="Description of the domain.")

    min_issues: int = Field(3, alias="MinIssues", ge=1, le=26, description="Minimum number of issues.")
    max_issues: int = Field(6, alias="MaxIssues", ge=1, le=26, description="Maximum number of issues.")
    min_values: int = Field(3, alias="MinValues", ge=1, le=26, description="Minimum number of values of an issue.")
    max_values: int = Field(6, alias="MaxValues", ge=1, le=26, description="Maximum number of values of an issue.")
    min_size: int = Field(0, alias="MinSize", ge=0, description="Minimum number of bids.")
    max_size: int = Field(100000, alias="MaxSize", ge=0, description="Maximum number of bids.")

    reservation_profileA: Optional[float] = Field(None, alias="ReservationProfileA", ge=0.0, le=1.0,
                                                  description="Target reservation value of Profile A. The reservation "
                                                              "bid of the domain is the closest common bid to the "
                                                              "target reservation values. None to ignore it.")
    reservation_profileB: Optional[float] = Field(None, alias="ReservationProfileB", ge=0.0, le=1.0,
                                                  description="Target reservation value of Profile B. The reservation "
                                                              "bid of the domain is the closest common bid to the "
                                                              "target reservation values. None to ignore it.")

    min_utility: Optional[float] = Field(None, alias="MinUtility", ge=0.0, le=1.0,
                                         description="Minimum value utility of each issue. The value utilities are "
                                                     "rescaled into [MinUtility, MaxUtility] only if both are given.")
    max_utility: Optional[float] = Field(None, alias="MaxUtility", ge=0.0, le=1.0,
                                         description="Maximum value utility of each issue. The value utilities are "
                                                     "rescaled into [MinUtility, MaxUtility] only if both are given.")

    min_opposition: float = Field(0.0, alias="MinOpposition", ge=0.0, le=1.0, description="Minimum opposition.")
    max_opposition: float = Field(1.0, alias="MaxOpposition", ge=0.0, le=1.0, description="Maximum opposition.")

    min_balance: float = Field(0.0, alias="MinBalance", ge=0.0, le=1.0, description="Minimum (absolute) balance score.")
    max_balance: float = Field(0.05, alias="MaxBalance", ge=0.0, le=1.0, description="Maximum (absolute) balance score.")

    apply_noise: bool = Field(True, alias="ApplyNoise",
                              description="Add a standard Gaussian noise to the issue weights and value utilities of "
                                          "the template. Without noise, both profiles are the same.")
    max_samples: int = Field(1000, alias="MaxSamples", gt=0, le=100000,
                             description="Maximum number of samples (domain structures and profile pairs) "
                                         "to satisfy the size, opposition and balance score constraints.")

    decimals: int = Field(4, alias="Decimals", ge=1, le=8,
                          description="Decimal places of the issue weights and value utilities; the issue weights "
                                      "still sum to 1. It also applies to the created and edited domains.")

    seed: Optional[int] = Field(None, alias="Seed", ge=0, lt=2 ** 32, description="Random seed.")

    @field_validator("namespace")
    @classmethod
    def check_namespace(cls, value: Optional[str]) -> Optional[str]:
        """
            This method checks that the namespace can be a folder path.

            :param value: Namespace
            :return: Namespace, or None for no namespace
        """
        return CatalogManager.namespace_name(value)

    @model_validator(mode="after")
    def __model_validator(self) -> 'RequestModel':
        if (self.min_utility is None) != (self.max_utility is None):
            raise ValueError("Give both the minimum and the maximum utility, or neither of them.")
        if self.min_issues > self.max_issues:
            raise ValueError(f"Minimum number of issues ({self.min_issues}) must be less than maximum number of issues ({self.max_issues})")
        if self.min_values > self.max_values:
            raise ValueError(f"Minimum number of values ({self.min_values}) must be less than maximum number of values ({self.max_values})")
        if self.min_size > self.max_size:
            raise ValueError(f"Minimum size ({self.min_size}) must be less than maximum size ({self.max_size})")
        if self.min_utility is not None and self.min_utility >= self.max_utility:
            raise ValueError(f"Minimum utility ({self.min_utility}) must be less than maximum utility ({self.max_utility})")
        if self.min_opposition > self.max_opposition:
            raise ValueError(f"Minimum opposition ({self.min_opposition}) must be less than maximum opposition ({self.max_opposition})")
        if self.min_balance > self.max_balance:
            raise ValueError(f"Minimum balance ({self.min_balance}) must be less than maximum balance ({self.max_balance})")

        return self
