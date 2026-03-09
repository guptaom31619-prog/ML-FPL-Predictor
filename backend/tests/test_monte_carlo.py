import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from monte_carlo import MonteCarloSimulator

# ---------------------------------------------------------------------------
# pytest-compatible tests (run via `pytest tests/`)
# ---------------------------------------------------------------------------

def test_simulate_player_points_non_negative():
    sim = MonteCarloSimulator(num_simulations=100)
    result = sim.simulate_player_points(5.0)
    assert result >= 0.0


def test_simulate_team_keys():
    sim = MonteCarloSimulator(num_simulations=200)
    players = [
        {"player_id": 1, "name": "Player A", "position": "FWD", "predicted_points": 8.0},
        {"player_id": 2, "name": "Player B", "position": "MID", "predicted_points": 6.0},
        {"player_id": 3, "name": "Player C", "position": "DEF", "predicted_points": 4.0},
    ]
    result = sim.simulate_team(players)
    for key in ("expected_points", "median_points", "max_points", "min_points", "std_dev", "distribution"):
        assert key in result, f"Missing key: {key}"


def test_simulate_team_expected_points_reasonable():
    sim = MonteCarloSimulator(num_simulations=500)
    players = [{"player_id": i, "name": f"P{i}", "position": "MID", "predicted_points": 5.0}
               for i in range(11)]
    result = sim.simulate_team(players)
    assert 20 < result["expected_points"] < 90


def test_simulate_captain_keys():
    sim = MonteCarloSimulator(num_simulations=200)
    player = {"player_id": 1, "name": "Salah", "predicted_points": 10.0}
    result = sim.simulate_captain(player)
    for key in ("name", "expected_points", "probability_haul", "probability_blank"):
        assert key in result, f"Missing key: {key}"


def test_simulate_captain_probabilities_sum_valid():
    sim = MonteCarloSimulator(num_simulations=500)
    player = {"player_id": 1, "name": "Haaland", "predicted_points": 12.0}
    result = sim.simulate_captain(player)
    assert 0.0 <= result["probability_haul"] <= 1.0
    assert 0.0 <= result["probability_blank"] <= 1.0


def test_distribution_probabilities_sum_to_one():
    sim = MonteCarloSimulator(num_simulations=1000)
    players = [
        {"name": "Player1", "predicted_points": 8},
        {"name": "Player2", "predicted_points": 7},
        {"name": "Player3", "predicted_points": 6},
    ]
    result = sim.simulate_team(players)
    total_prob = sum(result["distribution"].values())
    assert abs(total_prob - 1.0) < 0.01, f"Distribution sums to {total_prob}, expected ~1.0"


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_monte_carlo.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  Monte Carlo Simulator — Live Integration Test")
    print("=" * 60)

    players = [
        {"name": "Player1", "predicted_points": 8},
        {"name": "Player2", "predicted_points": 7},
        {"name": "Player3", "predicted_points": 6},
    ]

    # 1. Create simulator
    sim = MonteCarloSimulator(num_simulations=5000)
    print(f"\n[1] Simulator created — {sim.num_simulations} simulations, std_dev={sim.std_dev}")

    # 2. Run simulate_team
    print("\n[2] Running simulate_team()…")
    result = sim.simulate_team(players)

    # 3. Print expected_points
    print("\n[3] Results:")
    print(f"    Expected points : {result['expected_points']}")
    print(f"    Median points   : {result['median_points']}")
    print(f"    Max points      : {result['max_points']}")
    print(f"    Min points      : {result['min_points']}")
    print(f"    Std dev         : {result['std_dev']}")

    # 4. Print distribution
    print("\n[4] Score distribution:")
    for bucket, prob in result["distribution"].items():
        bar = "█" * int(prob * 50)
        print(f"    {bucket:>8s} : {prob:.4f}  {bar}")

    # 5. Verify distribution sums to ~1.0
    print("\n[5] Checking distribution probabilities sum to ~1.0…")
    total_prob = sum(result["distribution"].values())
    print(f"    Total: {total_prob:.4f}")
    if abs(total_prob - 1.0) < 0.01:
        print("    PASS")
    else:
        print(f"    FAIL — expected ~1.0, got {total_prob:.4f}")
        return False

    # 6. Captain simulation
    print("\n[6] Captain simulation:")
    for p in players:
        cap = sim.simulate_captain(p)
        print(f"    {cap['name']:>10s} — expected: {cap['expected_points']:5.1f} pts"
              f"  haul: {cap['probability_haul']*100:5.1f}%"
              f"  blank: {cap['probability_blank']*100:5.1f}%")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
