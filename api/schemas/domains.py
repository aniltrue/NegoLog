import math
from typing import Annotated, Dict, List, Mapping, Optional, Tuple, Union

from pydantic import ConfigDict, Field, StrictInt, model_validator

from api.schemas.common import Count, DomainName, MAX_DOMAIN_SIZE, MAX_GENERATED_DOMAINS, MAX_NAMED_ITEMS, Namespace, \
    Number, Response, Schema
from domain_generator import BundleModel, RequestModel

ItemCount = Annotated[Count, Field(ge=1, le=MAX_NAMED_ITEMS)]           #: Number of issues or values (lettered A-Z)


def decimals(value) -> str:
    """
        This method formats a number with 3 decimals for the domain list.

        :param value: Number, or None / NaN if it is missing (e.g., in the old catalogs)
        :return: The number with 3 decimals, or '-'
    """
    number = finite(value)

    return "-" if number is None else "%.3f" % number


def finite(value) -> Union[None, float]:
    """
        This method converts a number into a JSON-safe float.

        :param value: Number, or None (e.g., a measure missing in the old domains)
        :return: The number, or None for None, NaN and infinity
    """
    if value is None:
        return None

    number = float(value)

    return number if math.isfinite(number) else None


class Profile(Schema):
    """
        **Preference profile**:
            Issue weights and value utilities of a negotiator, as in 'profileA.json'.
    """
    model_config = ConfigDict(extra="ignore")

    issue_weights: Dict[str, Number] = Field(alias="issueWeights", description="Issue -> weight.")
    issues: Dict[str, Dict[str, Number]] = Field(description="Issue -> value -> utility.")


ReservationBid = Optional[Dict[str, str]]   #: Reservation bid of a domain as Issue -> value, or None


class DomainSpecs(Schema):
    """
        **Domain specifications**:
            The main measures of the bid space of a domain.
    """
    opposition: Union[None, float] = Field(alias="Opposition", description="Distance of Kalai point to (1, 1).")
    balance_score: Union[None, float] = Field(alias="BalanceScore", description="Balance of the utility distributions.")
    conflict_level: Union[None, float] = Field(None, alias="ConflictLevel",
                                               description="Ratio of the bid pairs in conflict (NegMAS).")
    balance_value_a: Union[None, float] = Field(None, alias="BalanceValueA", description="MiCRO balance value of A.")
    balance_value_b: Union[None, float] = Field(None, alias="BalanceValueB", description="MiCRO balance value of B.")
    balance_similarity: Union[None, float] = Field(None, alias="BalanceSimilarity",
                                                   description="Distance of the balance values to the Nash point.")
    number_of_bids: int = Field(alias="NumberOfBids", description="Number of all bids.")


class DomainInfo(Schema):
    """
        **Domain information**:
            A row of the domain catalog ('domains/catalog.xlsx').
    """
    real_name: str = Field(alias="RealName", description="Catalog name, e.g., 'Holiday' for 'domains/Human/domainHoliday'.")
    domain_name: str = Field(alias="DomainName", description="Display name, e.g., 'Domain0'.")
    namespace: Union[None, str] = Field(None, alias="Namespace",
                                        description="Namespace, e.g., 'A/B' for 'domains/A/B/domain0', or null.")
    domain_size: int = Field(alias="DomainSize", description="Number of bids.")
    issue_values: List[int] = Field(alias="IssueValues", description="Number of values of each issue.")
    opposition: str = Field(alias="Opposition", description="Opposition with 3 decimals, or '-'.")
    balance_score: str = Field(alias="BalanceScore", description="Balance score with 3 decimals, or '-'.")
    conflict_level: str = Field("-", alias="ConflictLevel", description="Conflict level with 3 decimals, or '-'.")
    balance_value_a: str = Field("-", alias="BalanceValueA", description="MiCRO balance value of A, or '-'.")
    balance_value_b: str = Field("-", alias="BalanceValueB", description="MiCRO balance value of B, or '-'.")
    balance_similarity: str = Field("-", alias="BalanceSimilarity",
                                    description="Distance of the MiCRO balance values to the Nash point, or '-'.")
    reservation_value_a: Union[None, float] = Field(alias="ReservationValueA", description="Reservation value of A.")
    reservation_value_b: Union[None, float] = Field(alias="ReservationValueB", description="Reservation value of B.")
    min_utility: Union[None, float] = Field(alias="MinUtility", description="Minimum utility of the bids.")
    max_utility: Union[None, float] = Field(alias="MaxUtility", description="Maximum utility of the bids.")
    description: Union[None, str] = Field(None, alias="Description", description="Description of the domain.")

    @classmethod
    def from_row(cls, row: Mapping) -> "DomainInfo":
        """
            This method creates the domain information from a catalog row or a domain generation result.

            :param row: Catalog row
            :return: Domain information
        """
        issue_values = [int(float(value)) for value in str(row["IssueValues"]).strip("[]").split(",") if value.strip()]
        opposition, balance_score = finite(row["Opposition"]), finite(row["BalanceScore"])
        description = row.get("Description")  # Missing or empty (NaN) in the old catalogs
        namespace = row.get("Namespace")

        return cls(real_name=str(row["DomainName"]),
                   domain_name="Domain" + str(row["DomainName"]),
                   namespace=namespace if isinstance(namespace, str) and namespace else None,
                   domain_size=int(row["Size"]),
                   issue_values=issue_values,
                   opposition="%.3f" % opposition if opposition is not None else "-",
                   balance_score="%.3f" % balance_score if balance_score is not None else "-",
                   conflict_level=decimals(row.get("ConflictLevel")),
                   balance_value_a=decimals(row.get("BalanceValueA")),
                   balance_value_b=decimals(row.get("BalanceValueB")),
                   balance_similarity=decimals(row.get("BalanceSimilarity")),
                   reservation_value_a=finite(row["ReservationValueA"]),
                   reservation_value_b=finite(row["ReservationValueB"]),
                   min_utility=finite(row["MinUtility"]),
                   max_utility=finite(row["MaxUtility"]),
                   description=description if isinstance(description, str) and description else None)


# Requests

class CreateDomainRequest(Schema):
    """
        **Manual domain**:
            Structure of a new domain. Its profiles are edited afterwards.
    """
    name: DomainName = Field(description="Domain name.")
    namespace: Namespace = Field(None, description="Namespace of the domain (e.g., 'A/B'), or null for no namespace.")
    number_of_issues: ItemCount = Field(alias="numberOfIssues", description="Number of issues.")
    number_of_values_per_issue: Dict[str, ItemCount] = Field(alias="numberOfValuesPerIssue",
                                                             description="Issue index ('0', '1', ...) -> number of "
                                                                         "values.")

    @model_validator(mode="after")
    def check_value_counts(self) -> "CreateDomainRequest":
        """
            This method checks that each issue has its number of values.

            :return: The request
        """
        for index in range(self.number_of_issues):
            if str(index) not in self.number_of_values_per_issue:
                raise ValueError(f"Enter the number of values for issue {index + 1}.")

        return self


class GenerateDomainsRequest(Schema, RequestModel):
    """
        **Domain generation**:
            Constraints of the randomly generated domains. The number of issues and values and the profiles are drawn
            at random until they satisfy the constraints. See 'domain_generator.generate_random_domain'.
    """
    number_of_domains: Annotated[Count, Field(ge=1, le=MAX_GENERATED_DOMAINS)] = Field(
        default=1, alias="numberOfDomains", description="Number of domains to generate.")
    name: DomainName = Field(alias="DomainName", description="Domain name; the prefix of the names for several domains.")
    max_size: Annotated[Count, Field(ge=0, le=MAX_DOMAIN_SIZE)] = Field(MAX_DOMAIN_SIZE, alias="MaxSize",
                                                                        description="Maximum number of bids.")

    @model_validator(mode="before")
    @classmethod
    def default_utility_range(cls, data):
        """
            This method drops the empty utility range of the Web UI (i.e., null), so the defaults are used.

            :param data: Request body
            :return: Request body without the empty utility range
        """
        if isinstance(data, Mapping):
            data = {key: value for key, value in data.items()
                    if not (key in ("MinUtility", "MaxUtility", "min_utility", "max_utility") and value is None)}

        return data


class GenerateBundleRequest(Schema, BundleModel):
    """
        **Domain bundle generation**:
            The domain bundle (see 'domain_generator.BundleModel') with the same keys as its YAML file. It generates at
            most MAX_GENERATED_DOMAINS domains.
    """
    size_ranges: List[Tuple[Annotated[StrictInt, Field(ge=0, le=MAX_DOMAIN_SIZE)],
                            Annotated[StrictInt, Field(ge=0, le=MAX_DOMAIN_SIZE)]]] = Field(
        default=[(0, MAX_DOMAIN_SIZE)], min_length=1,
        description="Domain size (number of bids) ranges as [minimum, maximum] pairs.")

    @model_validator(mode="before")
    @classmethod
    def check_number_of_domains(cls, data):
        """
            This method checks the number of domains before the domain requests of the bundle are validated.

            :param data: Request body
            :return: Request body
        """
        if isinstance(data, Mapping):
            lists = [data.get(key, [None]) for key in ["size_ranges", "opposition_ranges", "balance_ranges", "utility_ranges"]]
            repeat = data.get("repeat", 1)

            if all(isinstance(value, list) for value in lists) and isinstance(repeat, int):
                number = math.prod(len(value) for value in lists) * repeat

                if number > MAX_GENERATED_DOMAINS:
                    raise ValueError(f"A bundle can generate at most {MAX_GENERATED_DOMAINS} domains, got {number}.")

        return data


class EditDomainRequest(Schema):
    """
        **Domain profiles**:
            Edited profiles of a domain, to preview or to save.
    """
    profile_a: Profile = Field(alias="profileA", description="Profile A.")
    profile_b: Profile = Field(alias="profileB", description="Profile B.")
    reservation_bid: ReservationBid = Field(None, alias="reservationBid",
                                            description="Issue -> value of the outcome without an agreement, or null "
                                                        "(the reservation values are 0).")


class RemoveDomainsRequest(Schema):
    """
        **Domain removal**:
            Domains to remove from the catalog and the 'domains' directory.
    """
    domain_names: List[DomainName] = Field(alias="domainNames", min_length=1, description="Domain names.")


# Responses

class DomainList(Response):
    """
        **Domain list**:
            Domains of the catalog, or the domains that were just generated or saved.
    """
    domains: List[DomainInfo] = Field(description="Domains.")


class GeneratedBundle(DomainList):
    """
        **Generated domain bundle**:
            The generated domains of a bundle, and the names of the domains skipped after their last attempt.
    """
    failed: List[str] = Field(description="Names of the skipped domains.")


class CreatedDomain(Response):
    """
        **Created domain**:
            The domain created with default profiles.
    """
    domain: DomainInfo = Field(description="Created domain.")


class ProfilePair(Schema):
    """
        **Profiles**:
            Both profiles of a domain.
    """
    profile_a: Profile = Field(alias="ProfileA", description="Profile A.")
    profile_b: Profile = Field(alias="ProfileB", description="Profile B.")


class DomainProfiles(Response):
    """
        **Domain profiles**:
            Saved profiles and specifications of a domain.
    """
    profiles: ProfilePair = Field(description="Profiles.")
    reservation_bid: ReservationBid = Field(None, alias="reservationBid",
                                            description="Issue -> value of the outcome without an agreement, or null.")
    specs: DomainSpecs = Field(description="Specifications.")


class DomainPreview(Response):
    """
        **Domain preview**:
            Specifications of the edited (unsaved) profiles. The preview image is served as the bid space.
    """
    specs: DomainSpecs = Field(description="Specifications.")
