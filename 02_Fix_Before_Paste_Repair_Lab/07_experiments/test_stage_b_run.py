"""T14 stage B: the planning and checking steps of stage_b_run.py, on fixed fake days (fast).

The real run (about one minute) is not part of the tests: its output is results/stage_b_output.txt.
"""
import experiment as ex
import packages
import run_planner as rp
import stage_b_run as sb
from test_experiment_compare import fake_experiment


def test_alternatives_are_the_current_state_and_the_chosen_packages():
    alts = sb.alternatives()
    assert alts == [(0, None), (1, "ABC"), (2, "ACFG")]
    assert [letters for _, letters in alts[1:]] == list(packages.CHOSEN_PACKAGES)


def test_number_of_comparisons_is_every_pair():
    assert [sb.number_of_comparisons(j) for j in (2, 3, 4)] == [1, 3, 6]


def test_planning_uses_c_of_every_pair_and_takes_the_largest_n():
    pilots = [fake_experiment(name, seed) for name, seed in (("x", 1), ("y", 2), ("z", 3))]
    level1, level2, n_final = sb.plan_from_pilots(pilots)
    assert len(level1) == 3 and len(level2) == 3
    # C = 3 comparisons: the planned N is the one of run_planner with number_of_comparisons = 3
    direct = rp.plan_comparison(pilots[0].daily_rows, pilots[1].daily_rows,
                                ex.DIFFERENCE_TARGETS, 3)
    assert level2[("x", "y")] == direct
    assert level2[("x", "y")] != pilots[0].plan_comparison_with(pilots[1], 1)   # C = 1 is smaller
    every_n = [n for _, n in level1.values()] + [n for _, n in level2.values()]
    assert n_final == max(every_n)


def test_check_precision_passes_when_the_targets_are_met_and_asks_for_more_when_not():
    tight = [fake_experiment(n, s, days=400, profit=(0, 200), on_time=(0.3, 0.01), blocked=(0, 0))
             for n, s in (("x", 1), ("y", 2))]
    lines, extra = sb.check_precision(tight)
    assert extra == 0 and all("met=True" in line for line in lines if "met=" in line)

    loose = [fake_experiment(n, s, days=20, profit=(0, 3000), on_time=(0.3, 0.2), blocked=(0, 0))
             for n, s in (("x", 1), ("y", 2))]
    lines, extra = sb.check_precision(loose)
    assert extra > 0 and any("met=False" in line for line in lines)


def test_check_precision_uses_the_alpha_of_every_pair():
    """With 3 alternatives the half width of a difference uses alpha/(K*3): wider than with 2."""
    a = [fake_experiment(n, s, days=50) for n, s in (("x", 1), ("y", 2), ("z", 3))]
    three_lines, _ = sb.check_precision(a)
    two_lines, _ = sb.check_precision(a[:2])

    assert "0.005556" in "\n".join(three_lines) and "0.016667" in "\n".join(two_lines)
