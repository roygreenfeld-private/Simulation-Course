"""T13, step 1: the table of improvements (PDF p.6-7, "improvement packages").

An IMPROVEMENT is one of the items A..H of the PDF. A PACKAGE is a set of improvements that the
group chose to test. This file only describes the improvements as DATA: what each one
costs per day and which Config parameters it changes. It does not build a Config (that is
step 2, build_package_config) and it does not run anything.

Why data and not code: the PDF requires the alternatives to be implemented through parameters.
The simulation never changes. A package is a modified copy of Config (Config.create_modified_copy).

Letters. The PDF uses Hebrew letters; the code uses Latin ones, in the same order:
  A=alef  B=bet  C=gimel  D=dalet  E=he  F=vav  G=zayin  H=het

How the "changes" of one improvement are read (step 2 applies them):
  - a scalar or a list REPLACES the Config attribute (quality_queue_limit, shipment_departure_times)
  - a dict is a PARTIAL UPDATE of the Config dict: only the listed keys change, the rest stay
    (workers_per_station, first_failure_probability_by_route)
"""
import copy

from config import (COMPLEX_REPAIR_STATION_NAME, QUALITY_CHECK_STATION_NAME,
                    SHORT_REPAIR_STATION_NAME)
from enums import RepairRoute

# Rules of the PDF for every package (p.7).
MAX_DAILY_COST = 900
MIN_IMPROVEMENTS = 2

# The packages that the group chose to compare with the current state:
#   "ABC"  = one more short-repair technician, one more complex-repair technician and a second
#            quality inspector (760 per day): more staff at the three overloaded stations.
#   "ACFG" = one more short-repair technician, a second quality inspector, fast mode and
#            technician training (790 per day): more staff plus a better process; F and G
#            together use the combined failure probabilities (see COMBINATION_OVERRIDES).
# The reasons for the choice are in T12_report_cells.md.
CHOSEN_PACKAGES = ("ABC", "ACFG")

# The table below is the FULL list of the PDF (A..H), kept as data on purpose: a package is
# built from it, so no code depends on which packages were chosen. D, E and H were not chosen.
# H (urgent customers first) is not implemented and will not be: building a package that
# includes it is refused (its "implemented" flag is False).
IMPROVEMENTS = {
    # A: one more short-repair technician (2 -> 3)
    "A": {
        "cost": 240,
        "implemented": True,
        "changes": {"workers_per_station": {SHORT_REPAIR_STATION_NAME: 3}},
    },
    # B: one more complex-repair technician (2 -> 3)
    "B": {
        "cost": 300,
        "implemented": True,
        "changes": {"workers_per_station": {COMPLEX_REPAIR_STATION_NAME: 3}},
    },
    # C: a second quality inspector, shared queue (the queue limit stays 6)
    "C": {
        "cost": 220,
        "implemented": True,
        "changes": {"workers_per_station": {QUALITY_CHECK_STATION_NAME: 2}},
    },
    # D: quality waiting area 6 -> 12 devices
    "D": {
        "cost": 100,
        "implemented": True,
        "changes": {"quality_queue_limit": 12},
    },
    # E: a vehicle every 30 minutes, from 30 to 480 (capacity stays 8)
    "E": {
        "cost": 180,
        "implemented": True,
        "changes": {"shipment_departure_times": list(range(30, 481, 30))},
    },
    # F: fast mode. Short repair x 0.8 (also the repeat repair; the sampler applies it);
    #    first failure on the short route 0.12 -> 0.25
    "F": {
        "cost": 150,
        "implemented": True,
        "changes": {
            "short_repair_duration_factor": 0.8,
            "first_failure_probability_by_route": {RepairRoute.SHORT: 0.25},
        },
    },
    # G: technician training. First failure 0.05 (short) and 0.10 (complex). Durations unchanged
    "G": {
        "cost": 180,
        "implemented": True,
        "changes": {
            "first_failure_probability_by_route": {RepairRoute.SHORT: 0.05,
                                                   RepairRoute.COMPLEX: 0.10},
        },
    },
    # H: urgent customers first in the repair queues. NOT chosen and NOT implemented: building
    #    the stations with this flag raises NotImplementedError, and the package builder refuses
    #    any package that includes H (the flag below is False).
    "H": {
        "cost": 60,
        "implemented": False,
        "changes": {"prioritize_urgent_in_repair_queues": True},
    },
}

# Combinations whose effect is NOT the sum of the single effects (PDF p.7): "fast mode together
# with training: the first-failure probability is 0.15 on the short route and 0.10 on the complex
# one. All other effects add up." Failure probabilities cannot be added: F alone moves the short
# route by +0.13 and G alone by -0.07, and 0.12 + 0.13 - 0.07 = 0.18, not 0.15.
# The override is applied AFTER the single improvements, so it wins on the keys it names.
COMBINATION_OVERRIDES = {
    frozenset("FG"): {
        "first_failure_probability_by_route": {RepairRoute.SHORT: 0.15,
                                               RepairRoute.COMPLEX: 0.10},
    },
}


# ---------------------------------------------------------------- one package

def normalize_letters(letters):
    """Return the improvement letters of a package as a sorted tuple, after checking the rules.

    `letters` may be a string ("CFG") or any iterable of letters. A package is a SET of
    improvements, so a repeated letter is an error (it would be paid for once but looks like two).
    The checks are in this order, so the message names the first real problem:
      unknown letter -> repeated letter -> fewer than MIN_IMPROVEMENTS -> not implemented
      -> cost above MAX_DAILY_COST.
    """
    letters = list(letters)
    unknown = [letter for letter in letters if letter not in IMPROVEMENTS]
    if unknown:
        raise ValueError(f"unknown improvement letter(s): {unknown}")
    if len(set(letters)) != len(letters):
        raise ValueError(f"a package is a set of improvements, but a letter repeats: {letters}")
    if len(letters) < MIN_IMPROVEMENTS:
        raise ValueError(f"a package needs at least {MIN_IMPROVEMENTS} improvements, got {letters}")
    not_implemented = [letter for letter in letters if not IMPROVEMENTS[letter]["implemented"]]
    if not_implemented:
        raise NotImplementedError(f"improvement(s) {not_implemented} are not implemented yet "
                                  "(package H needs the urgent-first queue)")
    ordered = tuple(sorted(letters))
    if package_cost(ordered) > MAX_DAILY_COST:
        raise ValueError(f"package {''.join(ordered)} costs {package_cost(ordered)} per day, "
                         f"more than {MAX_DAILY_COST}")
    return ordered


def package_cost(letters):
    """Cost per day of a set of improvement letters: the sum of the single costs (PDF p.7).

    The cost of F+G is 150 + 180 = 330: the combination changes failure probabilities,
    not what the package costs.
    """
    return sum(IMPROVEMENTS[letter]["cost"] for letter in letters)


def _apply_changes(updates, base_config, changes):
    """Fold one set of changes into `updates` (the keyword arguments of create_modified_copy).

    A dict value is a partial update: it starts from what `updates` already holds for that
    parameter (a previous improvement) or else from the base value, and only the named keys
    change. Any other value replaces the parameter.
    """
    for name, value in changes.items():
        if isinstance(value, dict):
            merged = updates.get(name)
            if merged is None:
                merged = copy.deepcopy(getattr(base_config, name))
            merged.update(value)
            updates[name] = merged
        else:
            updates[name] = copy.deepcopy(value)


def build_package_config(base_config, letters):
    """Return a NEW Config with the improvements of the package applied.

    The simulation does not change: only parameters do (PDF: alternatives through parameters).
    Order of work: validate -> single improvements in alphabetical order -> combination
    overrides -> package cost -> one create_modified_copy, which also runs Config.validate.
    base_config is never modified. package_cost_per_day is SET to the package cost, not added to
    what base_config already holds.
    """
    ordered = normalize_letters(letters)
    updates = {}
    for letter in ordered:
        _apply_changes(updates, base_config, IMPROVEMENTS[letter]["changes"])
    for combination, changes in COMBINATION_OVERRIDES.items():
        if combination <= set(ordered):
            _apply_changes(updates, base_config, changes)
    updates["package_cost_per_day"] = package_cost(ordered)
    return base_config.create_modified_copy(**updates)


# ---------------------------------------------------------------- the list of packages (T12)

def check_package_list(packages):
    """Check the rules of the PDF for the whole list of packages the group chose (p.7).

    At least two packages, all different, each valid by normalize_letters, and at least one
    includes F (fast mode). Returns the packages as sorted tuples.
    """
    checked = [normalize_letters(letters) for letters in packages]
    if len(checked) < 2:
        raise ValueError("at least two packages are required")
    if len(set(checked)) != len(checked):
        raise ValueError("the same package appears twice")
    if not any("F" in letters for letters in checked):
        raise ValueError("at least one package must include F (fast mode)")
    return checked
