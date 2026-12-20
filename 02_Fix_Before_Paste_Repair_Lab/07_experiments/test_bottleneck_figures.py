"""Tests of the T11 figure script: the numbers it prints are computed by small, checkable functions."""
import os

import pytest

import baseline_analysis as ba
import bottleneck_figures as bf


def test_queue_profile_is_the_mean_over_days_at_each_grid_point():
    rows = [{f"queue x @{t}": 2.0 for t in ba.PROFILE_TIMES}, {f"queue x @{t}": 4.0 for t in ba.PROFILE_TIMES}]
    assert bf.queue_profile(rows, "x") == [3.0] * len(ba.PROFILE_TIMES)


def test_csv_round_trip_keeps_the_rows(tmp_path):
    rows = ba.run_many_days(2, 90010)
    path = tmp_path / "days.csv"
    ba.save_rows(rows, path)
    loaded = bf.load_rows(path)
    assert len(loaded) == 2
    assert loaded[0]["net daily profit"] == pytest.approx(rows[0]["net daily profit"])
    assert loaded[1][f"queue quality_check @{ba.PROFILE_TIMES[-1]}"] == rows[1][f"queue quality_check @{ba.PROFILE_TIMES[-1]}"]


def test_all_figures_are_written(tmp_path, monkeypatch):
    monkeypatch.setattr(bf, "FIGURES", str(tmp_path))
    rows = bf.load_rows(bf.DEFAULT_CSV)
    bf.figure_queue_profile(rows)
    bf.figure_utilization(rows)
    bf.figure_outcome_by_group(rows)
    bf.figure_money(rows)
    bf.figure_blocking(rows)
    assert len(os.listdir(tmp_path)) == 5
