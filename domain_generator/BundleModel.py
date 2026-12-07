import itertools
import re
from typing import Annotated, Any, Dict, List, Tuple, Union

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator

from .CatalogManager import CatalogManager
from .RequestModel import RequestModel

Range = Tuple[Annotated[float, Field(ge=0., le=1.)], Annotated[float, Field(ge=0., le=1.)]]  #: (Minimum, Maximum)
SizeRange = Tuple[Annotated[StrictInt, Field(ge=0)], Annotated[StrictInt, Field(ge=0)]]      #: (Minimum, Maximum)


class BundleModel(BaseModel):
    """
        **Domain bundle**:
            It describes a set of random domains, one for each combination (i.e., Cartesian product) of the given
            size ranges, opposition ranges, balance score ranges and value utility ranges, *repeat* times each. The domains
            are named as the optional prefix followed by their order (e.g., *Bundle1*, *Bundle2*, ... or *1*, *2*, ...
            without a prefix), continuing from the last number of the prefix in the catalog, and they are placed into
            the namespace if it is given. A domain which does not satisfy its constraints is
            tried again with another seed, up to *max_try* times. It can be given via a YAML file, CLI arguments
            (*generate_domains.py*) or Python. The field names are the keys of the YAML file.
    """
    model_config = ConfigDict(extra="forbid")

    prefix: str = Field(default="", description="Prefix of the domain names, i.e., the domains are named as prefix1, "
                                                "prefix2, ... (or 1, 2, ... without a prefix), continuing from the "
                                                "last number of the prefix in the catalog.")
    namespace: Union[None, str] = Field(default=None,
                                        description="Namespace of the domains, i.e., domains/<namespace>/. Its levels "
                                                    "are separated by '/' (e.g., 'A/B'). 'null' for no namespace.")
    size_ranges: List[SizeRange] = Field(default=[(0, 100000)], min_length=1,
                                         description="Domain size (number of bids) ranges as [minimum, maximum] "
                                                     "pairs.")
    opposition_ranges: List[Range] = Field(default=[(0., 1.)], min_length=1,
                                           description="Opposition ranges as [minimum, maximum] pairs.")
    balance_ranges: List[Range] = Field(default=[(0., .05)], min_length=1,
                                        description="Absolute balance score ranges as [minimum, maximum] pairs.")
    utility_ranges: List[Union[None, Range]] = Field(default=[None], min_length=1,
                                                     description="Value utility ranges as [minimum, maximum] pairs; "
                                                                 "'null' for no rescaling of the value utilities.")
    repeat: StrictInt = Field(default=1, gt=0, description="Number of domains for each combination.")
    max_try: StrictInt = Field(default=3, gt=0,
                               description="Maximum number of attempts for each domain. Each attempt has another "
                                           "seed.")
    seed: Union[None, StrictInt] = Field(default=None, ge=0, lt=2 ** 32,
                                         description="Random seed. The i-th domain (starting from 0) gets seed + i, "
                                                     "and seed + i + k * N in its k-th retry, where N is the number "
                                                     "of domains. 'null' for no seed, i.e., each attempt is random.")
    settings: Dict[str, Any] = Field(default={},
                                     description="Other fields of the domain request (RequestModel) shared by all "
                                                 "domains, e.g., MinIssues, MaxValues, ReservationProfileA and "
                                                 "MaxSamples.")

    @field_validator("prefix")
    @classmethod
    def check_prefix(cls, value: str) -> str:
        """
            This method checks that the domain names can be folder names.

            :param value: Prefix, empty for no prefix
            :return: Prefix
        """
        return "" if not value.strip() else CatalogManager.domain_name(value)

    @field_validator("namespace")
    @classmethod
    def check_namespace(cls, value: Union[None, str]) -> Union[None, str]:
        """
            This method checks that the namespace can be a folder path.

            :param value: Namespace
            :return: Namespace, or None for no namespace
        """
        return CatalogManager.namespace_name(value)

    @model_validator(mode="after")
    def check_ranges(self) -> 'BundleModel':
        """
            This method checks that each range is given as [minimum, maximum], the settings do not include the fields
            determined by the bundle, and each domain request is valid.

            :return: Domain bundle
        """
        for field in ["size_ranges", "opposition_ranges", "balance_ranges", "utility_ranges"]:
            for minimum, maximum in [value for value in getattr(self, field) if value is not None]:
                if minimum > maximum:
                    raise ValueError(f"Each range in {field} must be [minimum, maximum], got [{minimum}, {maximum}].")

        fields = {"DomainName", "Namespace", "MinSize", "MaxSize", "Seed", "MinOpposition", "MaxOpposition", "MinBalance", "MaxBalance",
                  "MinUtility", "MaxUtility"}

        if fields & self.settings.keys():
            raise ValueError(f"settings cannot include {sorted(fields & self.settings.keys())}; they are determined "
                             f"by the bundle.")

        self.requests()  # Each domain request must be valid

        return self

    def start(self, names: List[str]) -> int:
        """
            This method finds the first number of the domain names, i.e., the number after the last *prefix<number>*
            among the existing domain names. The names are compared case-insensitively as in Windows folders.

            :param names: Existing domain names (e.g., of the catalog)
            :return: First number, 1 if no name has the prefix
        """
        pattern = re.compile(re.escape(self.prefix) + r"(\d+)", re.IGNORECASE)
        numbers = [int(match.group(1)) for match in map(pattern.fullmatch, names) if match is not None]

        return max(numbers, default=0) + 1

    def requests(self, attempt: int = 0, start: int = 1) -> List[RequestModel]:
        """
            This method generates the domain request of each domain in order. Each attempt has different seeds, so
            the seeds of all domains and attempts are distinct.

            :param attempt: Attempt number, starting from 0. *Default*: The first attempt
            :param start: Number of the first domain name (see *start*). *Default*: 1
            :return: List of domain requests
        """
        title = f"Domain bundle '{self.prefix}'" if self.prefix else "Domain bundle"
        combinations = list(itertools.product(self.size_ranges, self.opposition_ranges, self.balance_ranges,
                                              self.utility_ranges, range(self.repeat)))
        requests = []

        for index, (size, opposition, balance, utility, _) in enumerate(combinations):
            seed = None if self.seed is None else (self.seed + index + attempt * len(combinations)) % 2 ** 32
            utility = (None, None) if utility is None else utility

            description = (f"{title}: Size=[{size[0]}, {size[1]}], Opposition=[{opposition[0]}, "
                           f"{opposition[1]}], Balance=[{balance[0]}, {balance[1]}]")

            if utility[0] is not None:
                description += f", Utility=[{utility[0]}, {utility[1]}]"

            requests.append(RequestModel(**{"Description": description, **self.settings,
                                            "DomainName": f"{self.prefix}{start + index}",
                                            "Namespace": self.namespace,
                                            "MinSize": size[0], "MaxSize": size[1],
                                            "MinOpposition": opposition[0], "MaxOpposition": opposition[1],
                                            "MinBalance": balance[0], "MaxBalance": balance[1],
                                            "MinUtility": utility[0], "MaxUtility": utility[1],
                                            "Seed": seed}))

        return requests
