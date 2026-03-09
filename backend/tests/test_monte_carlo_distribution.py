"""Tests for Monte Carlo simulation distribution properties."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pytest

from monte_carlo import MonteCarloSimulator

PLAYERS = [
    {"player_id": 1, "name": "GK1",  "position": "GK",  "predicted_points": 5.0},
    {"player_id": 2, "name": "DEF1", "position": "DEF", "predicted_points": 6.0},
    {"player_id": 3, "name": "DEF2", "position": "DEF", "predicted_points": 5.5},
    {"player_id": 4, "name": "DEF3", "position": "DEF", "predicted_points": 4.8},
    {"player_id": 5, "name": "DEF4", "position": "DEF", "predicted_points": 4.2},
    {"player_id": 6, "name": "MID1", "position": "MID", "predicted_points": 8.0},
    {"player_id": 7, "name": "MID2", "position": "MID", "predicted_points": 7.5},
    {"player_id": 8, "name": "MID3", "position": "MID", "predicted_points": 6.0},
    {"player_id": 9, "name": "MID4", "position": "MID", "predicted_points": 5.5},
    {"player_id": 10, "name": "FWD1", "position": "FWD", "predicted_points": 7.0},
    {"player_id": 11, "name": "FWD2", "position": "FWD", "predicted_points": 6.5},
]

NUM_SIMS = 50_000


@pytest.fixture(scope="module")
def sim_result():
    np.random.seed(42)
    sim = MonteCarloSimulator(num_simulations=NUM_SIMS)
    return sim.simulate_team(PLAYERS)


def test_distribution_sums_to_one(sim_result):
    total = sum(sim_result["distribution"].values())
    assert abs(total - 1.0) < 0.01


def test_expected_points_equals_simulation_average(sim_result):
    means = np.array([p["predicted_points"] for p in PLAYERS])
    n = len(means)
    np.random.seed(42)
    samples = np.clip(
        np.random.normal(loc=means, scale=2.5, size=(NUM_SIMS, n)),
        0, None,
    )
    manual_avg = float(samples.sum(axis=1).mean())
    assert abs(sim_result["expected_points"] - manual_avg) < 0.5


def test_no_negative_min_points(sim_result):
    assert sim_result["min_points"] >= 0.0


def test_no_negative_player_simulated_means(sim_result):
    for p in sim_result["top_performers"]:
        assert p["simulated_mean"] >= 0.0


def test_max_greater_or_equal_to_expected(sim_result):
    assert sim_result["max_points"] >= sim_result["expected_points"]


def test_median_within_reasonable_range(sim_result):
    assert sim_result["min_points"] <= sim_result["median_points"] <= sim_result["max_points"]


def test_std_dev_is_positive(sim_result):
    assert sim_result["std_dev"] > 0


def test_all_buckets_present(sim_result):
    expected_buckets = {"< 40", "40-50", "50-60", "60-70", "70-80", "80-90", "90-100", "100+"}
    assert set(sim_result["distribution"].keys()) == expected_buckets


def test_captain_simulation_no_negative():
    np.random.seed(42)
    sim = MonteCarloSimulator(num_simulations=NUM_SIMS)
    result = sim.simulate_captain({"name": "Star", "predicted_points": 8.0})
    assert result["expected_points"] >= 0.0
    assert 0.0 <= result["probability_haul"] <= 1.0
    assert 0.0 <= result["probability_blank"] <= 1.0
