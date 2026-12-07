import json
import os
import warnings
from tempfile import TemporaryDirectory
from typing import Dict, List, Optional, Union

import numpy as np

import nenv
from .GeneratorConfig import CONFIG
from nenv.utils.tournament_graphs import plt, MATPLOTLIB_STYLE, SERIES_COLORS, SURFACE_COLOR, TEXT_PRIMARY,     TEXT_SECONDARY



def round_weights(weights: List[float], decimals: int) -> List[float]:
    """
        Round the issue weights to the given decimal places, so that they still sum to 1 exactly (i.e., the largest
        remainder method on units of :math:`10^{-decimals}`). A positive weight gets at least one unit, if possible.

        :param weights: Nonnegative issue weights
        :param decimals: Decimal places
        :return: Rounded weights summing to 1
    """
    units = 10 ** decimals
    weights = np.asarray(weights, dtype=float)
    total = weights.sum()
    weights = np.full(len(weights), 1. / len(weights)) if total <= 0 else weights / total

    raw = weights * units
    rounded = np.floor(raw).astype(int)

    # Distribute the remaining units by the largest remainders (ties: the first issue)
    for i in np.argsort(-(raw - rounded), kind="stable")[:units - rounded.sum()]:
        rounded[i] += 1

    # A positive weight must not vanish: take a unit from the largest weight
    for i in np.where((rounded == 0) & (weights > 0))[0]:
        j = int(np.argmax(rounded))

        if rounded[j] > 1:
            rounded[j] -= 1
            rounded[i] += 1

    return [round(int(unit) / units, decimals) for unit in rounded]


def round_preference(preference: nenv.EditablePreference, decimals: int) -> nenv.EditablePreference:
    """
        A copy of the preference whose issue weights and value utilities are rounded to the given decimal places. The
        issue weights still sum to 1 (see *round_weights*), and the domain information (e.g., the vectorized bids) is
        shared.

        :param preference: Preference
        :param decimals: Decimal places
        :return: Rounded copy of the preference
    """
    rounded = preference.copy()
    issues = preference.issues

    for issue, weight in zip(issues, round_weights([preference.get_issue_weight(issue) for issue in issues],
                                                   decimals)):
        rounded.set_issue_weight(issue, weight)

        for value in issue.values:
            utility = min(max(round(float(preference.get_value_weight(issue, value)), decimals), 0.), 1.)
            rounded.set_value_weight(issue, value, utility)

    if rounded.reservation_bid is not None:  # Its utility is recalculated with the rounded weights
        rounded.set_reservation_bid(rounded.reservation_bid.content)

    return rounded


def round_metric(value: Optional[float]) -> Optional[float]:
    """
        Round a value of the domain information to *metric_decimals* decimal places of the settings
        (*domain_generator/config.yaml*).

        :param value: Value, or None
        :return: Rounded value, or None
    """
    return None if value is None else round(float(value), CONFIG.metric_decimals)


def draw_bid_space(bid_space: nenv.BidSpace, opposition: float, balance_score: float, save_path: str):
    """
        Draw the bid space with the Pareto frontier, Nash and Kalai points, and the reservation bid with the offers
        that both agents prefer to no agreement, and save it as a JPEG. JPEG keeps the image of the large domains
        (i.e., dense offers) small.

        :param bid_space: Bid space of the domain
        :param opposition: Opposition score
        :param balance_score: Balance score
        :param save_path: JPEG file path
        :return: Nothing
    """
    points = np.array([[bid.utility_a, bid.utility_b] for bid in bid_space.bid_points])
    pareto = np.array([[bid.utility_a, bid.utility_b] for bid in bid_space.pareto])
    nash, kalai = bid_space.nash_point, bid_space.kalai_point
    reservation = bid_space.prefA.reservation_bid is not None
    reservation_a, reservation_b = bid_space.prefA.reservation_value, bid_space.prefB.reservation_value

    subtitle = "%d bids, %d issues  |  opposition: %.4f  |  balance: %.4f" %                (points.shape[0], len(bid_space.prefA.issues), opposition, balance_score)

    if reservation:
        subtitle += "  |  reservation A/B: %.2f/%.2f" % (reservation_a, reservation_b)

    with plt.rc_context(MATPLOTLIB_STYLE):
        fig, ax = plt.subplots(figsize=(7, 7))

        # Offers are many; small faded dots keep the Pareto frontier readable
        ax.scatter(points[:, 0], points[:, 1], color=SERIES_COLORS[0], s=6, alpha=0.35, linewidths=0,
                   label="Offer", zorder=2)
        # A thick dark red line, in contrast with the blue offers
        ax.plot(pareto[:, 0], pareto[:, 1], color="#a50f15", linewidth=3.2, marker="o", markersize=4.5,
                solid_joinstyle="round", solid_capstyle="round", label="Pareto", zorder=3)

        # The offers that any agent does not prefer to no agreement are grayed out and hatched as a forbidden area
        if reservation:
            for x, y in [([-0.01, reservation_a], (-0.01, 1.01)), ([reservation_a, 1.01], (-0.01, reservation_b))]:
                ax.fill_between(x, *y, color=TEXT_SECONDARY, alpha=0.06, linewidth=0, zorder=1)

                with plt.rc_context({"hatch.linewidth": 0.6}):
                    ax.fill_between(x, *y, facecolor="none", edgecolor=TEXT_SECONDARY + "40", hatch="///",
                                    linewidth=0, zorder=1)
            ax.axvline(reservation_a, color=SERIES_COLORS[1], linestyle="--", linewidth=1., zorder=1)
            ax.axhline(reservation_b, color=SERIES_COLORS[1], linestyle="--", linewidth=1., zorder=1)
            ax.scatter(reservation_a, reservation_b, color=SERIES_COLORS[1], marker="X", s=110,
                       edgecolors=SURFACE_COLOR, linewidths=1., label="Reservation", zorder=5)

        # Kalai is a ring under Nash, so both are visible when they are the same bid
        ax.scatter(kalai.utility_a, kalai.utility_b, facecolors="none", marker="o", s=220, edgecolors=TEXT_PRIMARY,
                   linewidths=1.8, label="Kalai", zorder=4)
        ax.scatter(nash.utility_a, nash.utility_b, color=TEXT_PRIMARY, marker="*", s=180, edgecolors=SURFACE_COLOR,
                   linewidths=1., label="Nash", zorder=5)

        # A small margin, so the offers on the borders are not clipped
        ax.set_xlim(-0.01, 1.01)
        ax.set_ylim(-0.01, 1.01)
        ax.set_aspect("equal")
        ax.grid(True)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)

        ax.text(0., 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=TEXT_SECONDARY, va="bottom")

        ax.set_xlabel("Profile A")
        ax.set_ylabel("Profile B")

        # Below the plot, so it never covers the offers
        legend = ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=5, frameon=False, markerscale=0.8)

        for handle in legend.legend_handles:  # The faded offers are hard to see in the legend
            handle.set_alpha(1.)

        legend.legend_handles[0].set_sizes([30.])

        fig.savefig(save_path, dpi=CONFIG.bid_space_dpi, bbox_inches="tight",
                    pil_kwargs={"quality": CONFIG.bid_space_quality})
        plt.close(fig)


def reservation_content(preference: nenv.Preference) -> Optional[Dict[str, str]]:
    """
        The reservation bid of the preference as IssueName - ValueName pairs, as in the profile JSON file.

        :param preference: Preference
        :return: Reservation bid as IssueName - ValueName pairs, or None
    """
    bid = preference.reservation_bid

    if bid is None:
        return None

    return {str(issue): value for issue, value in bid}


def save_domain(path: str, name: str, preference_a: nenv.EditablePreference,
                preference_b: nenv.EditablePreference, description: Optional[str] = None) -> dict:
    """
        Save the profiles, the specifications and the bid space image of a domain into *path/domain<name>/*. The files
        are written into a staging folder first, so a failure keeps the previous domain.

        :param path: Output directory
        :param name: Domain name
        :param preference_a: Profile A
        :param preference_b: Profile B
        :param description: Description of the domain, or None
        :return: Catalog row of the domain
    """
    bid_space = nenv.BidSpace(preference_a, preference_b)

    nash_point, kalai_point = bid_space.nash_point, bid_space.kalai_point

    opposition = bid_space.calculate_opposition()
    balance_score = bid_space.calculate_balance_score()

    utilities_a, utilities_b = bid_space.vectorized_utilities
    conflict = bid_space.calculate_conflict_level()
    balance_a, balance_b = bid_space.calculate_balance_values()
    balance_similarity = bid_space.calculate_balance_similarity()

    min_utility = float(min(np.min(utilities_a), np.min(utilities_b)))
    max_utility = float(max(np.max(utilities_a), np.max(utilities_b)))

    issue_values = [len(issue.values) for issue in preference_a.issues]

    specs = {
        "Name": "Domain%s" % name,
        "NumberOfBids": len(bid_space),
        "NumberOfIssues": len(issue_values),
        "IssueValues": issue_values,
        "Opposition": round_metric(opposition),
        "BalanceScore": round_metric(balance_score),
        "ConflictLevel": round_metric(conflict),
        "BalanceValue_A": round_metric(balance_a),
        "BalanceValue_B": round_metric(balance_b),
        "BalanceSimilarity": round_metric(balance_similarity),
        "Product Score": round_metric(nash_point.product_score),
        "KalaiSocialWelfare": round_metric(bid_space.kalai_social_welfare),
        "Nash_A": round_metric(nash_point.utility_a),
        "Nash_B": round_metric(nash_point.utility_b),
        "Kalai_A": round_metric(kalai_point.utility_a),
        "Kalai_B": round_metric(kalai_point.utility_b),
        "NashBid": str(nash_point.bid),
        "KalaiBid": str(kalai_point.bid),
        "ReservationBid": reservation_content(preference_a),
        "ReservationValueProfileA": round_metric(preference_a.reservation_value),
        "ReservationValueProfileB": round_metric(preference_b.reservation_value),
        "MinUtility": round_metric(min_utility),
        "MaxUtility": round_metric(max_utility),
        "Description": description
    }

    os.makedirs(path, exist_ok=True)

    target = os.path.join(path, "domain%s" % name)

    with TemporaryDirectory(prefix=".domain-", dir=path) as temporary:
        folder = os.path.join(temporary, "domain%s" % name)
        os.makedirs(folder)

        # Draw bidspace
        draw_bid_space(bid_space, opposition, balance_score, os.path.join(folder, "bid_space.jpg"))

        # specs.json
        with open(os.path.join(folder, "specs.json"), "w") as f:
            json.dump(specs, f, indent=1)

        # Profile JSON
        for file_name, preference in [("profileA.json", preference_a), ("profileB.json", preference_b)]:
            profile_data = {
                "reservationBid": reservation_content(preference),
                "issueWeights": {issue.name: float(weight) for issue, weight in preference.issue_weights.items()},
                "issues": {issue.name: {value: float(weight) for value, weight in preference.value_weights[issue].items()}
                           for issue in preference.issues}
            }

            with open(os.path.join(folder, file_name), "w") as f:
                json.dump(profile_data, f, indent=1)

        # Replace the previous domain
        previous = os.path.join(temporary, "previous")

        if os.path.exists(target):
            os.replace(target, previous)

        try:
            os.replace(folder, target)
        except OSError:
            if os.path.exists(previous):
                os.replace(previous, target)

            raise

    # Row of catalog.xlsx
    return {
        "DomainName": name,
        "Size": len(bid_space),
        "NumberOfIssue": len(issue_values),
        "IssueValues": issue_values,
        "Opposition": round_metric(opposition),
        "BalanceScore": round_metric(balance_score),
        "AbsBalanceScore": round_metric(abs(balance_score)),
        "ConflictLevel": round_metric(conflict),
        "BalanceValueA": round_metric(balance_a),
        "BalanceValueB": round_metric(balance_b),
        "BalanceSimilarity": round_metric(balance_similarity),
        "ProductScore": round_metric(nash_point.product_score),
        "KalaiSocialWelfare": round_metric(bid_space.kalai_social_welfare),
        "ReservationValueA": round_metric(preference_a.reservation_value),
        "ReservationValueB": round_metric(preference_b.reservation_value),
        "NashA": round_metric(nash_point.utility_a),
        "NashB": round_metric(nash_point.utility_b),
        "KalaiA": round_metric(kalai_point.utility_a),
        "KalaiB": round_metric(kalai_point.utility_b),
        "MinUtility": round_metric(min_utility),
        "MaxUtility": round_metric(max_utility),
        "Description": description  # The last column of the catalog
    }
