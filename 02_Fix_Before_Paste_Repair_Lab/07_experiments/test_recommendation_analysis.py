import pytest

import experiment as ex
import packages
import recommendation_analysis as ra
from enums import FinalStatus, RepairRoute

DAYS = 3


def saved_from_run(experiment):
    experiment.add_replications(DAYS)
    return [{"seed": experiment.base_random_seed + i, **{m: row[m] for m in ex.METRIC_NAMES}}
            for i, row in enumerate(experiment.daily_rows)]


@pytest.fixture(scope="module")
def results():
    analysed = []
    for j, letters in ((0, None), (1, packages.CHOSEN_PACKAGES[1])):
        saved = saved_from_run(ex.make_experiment(letters, j, "final"))
        analysed.append(ra.analyse_alternative(ex.make_experiment(letters, j, "final"), saved))
    return analysed


def test_profit_parts_add_up_to_the_difference_in_profit(results):
    current, package = results
    parts = ra.profit_difference(package, current)
    total = parts.pop("total")
    assert sum(parts.values()) == pytest.approx(total)
    assert total == pytest.approx(package["means"]["profit"] - current["means"]["profit"])


def test_package_cost_counts_against_the_package(results):
    current, package = results
    assert ra.profit_difference(package, current)[ra.PACKAGE_COST] < 0


@pytest.mark.parametrize("family", ["group", "device type", "route", "group and route"])
def test_segments_of_a_family_cover_all_devices(results, family):
    # every device is diagnosed on these days, so also the route families cover everyone
    for result in results:
        everyone = result["segments"][("all", "all")]
        for name in ("devices", ra.REVENUE, ra.REPAIRS_STARTED, ra.REPAIR_MINUTES):
            total = sum(c[name] for (f, _), c in result["segments"].items() if f == family)
            assert total == pytest.approx(everyone[name]), name


def test_segment_totals_agree_with_the_day_measures(results):
    for result in results:
        everyone = result["segments"][("all", "all")]
        assert everyone["devices"] == pytest.approx(result["means"]["devices"])
        assert everyone[ra.REVENUE] == pytest.approx(result["means"][ra.REVENUE])
        assert sum(everyone[s.name] for s in FinalStatus) == pytest.approx(everyone["devices"])


def test_shares_of_a_segment_add_up_to_one(results):
    for result in results:
        for counts in result["segments"].values():
            assert sum(ra.shares(counts).values()) == pytest.approx(1)


def test_a_day_that_differs_from_the_saved_day_is_refused():
    saved = saved_from_run(ex.make_experiment(None, 0, "final"))
    saved[1][ex.PROFIT] += 1
    with pytest.raises(RuntimeError):
        ra.analyse_alternative(ex.make_experiment(None, 0, "final"), saved)


def test_repairs_started_and_minutes_explain_the_repair_costs(results):
    # spare parts are paid once per device that started a repair, labor per billed minute
    for result, (j, letters) in zip(results, ((0, None), (1, packages.CHOSEN_PACKAGES[1]))):
        config = ex.make_experiment(letters, j, "final").config
        short, complex_ = (result["segments"][("route", r.name.lower())] for r in (RepairRoute.SHORT, RepairRoute.COMPLEX))
        parts = (short[ra.REPAIRS_STARTED] * config.spare_parts_cost_by_route[RepairRoute.SHORT]
                 + complex_[ra.REPAIRS_STARTED] * config.spare_parts_cost_by_route[RepairRoute.COMPLEX])
        minutes = short[ra.REPAIR_MINUTES] + complex_[ra.REPAIR_MINUTES]
        assert parts == pytest.approx(result["means"]["spare parts"])
        assert minutes * config.repair_cost_per_minute == pytest.approx(result["means"]["repair labor"])
