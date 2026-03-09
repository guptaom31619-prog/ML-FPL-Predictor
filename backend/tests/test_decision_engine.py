import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from decision_engine import FPLDecisionEngine

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "model.pkl")

REQUIRED_KEYS = [
    "team_projection",
    "top_captains",
    "bench_order",
    "transfer_plan",
    "chip_recommendation",
    "team_score_distribution",
    "captain_risk_profile",
    "player_predictions",
    "explanations",
]


def _get_valid_player_ids(engine, xi_count=11, bench_count=4):
    """Pick real player IDs from live data so the engine can look them up."""
    df = engine.players
    positions = {"GK": [], "DEF": [], "MID": [], "FWD": []}
    for _, row in df.iterrows():
        pos = row["position"]
        if pos in positions:
            positions[pos].append(int(row["player_id"]))

    xi_ids = (
        positions["GK"][:1]
        + positions["DEF"][:4]
        + positions["MID"][:4]
        + positions["FWD"][:2]
    )
    bench_ids = (
        positions["GK"][1:2]
        + positions["DEF"][4:5]
        + positions["MID"][4:5]
        + positions["FWD"][2:3]
    )
    return xi_ids[:xi_count], bench_ids[:bench_count]


# ---------------------------------------------------------------------------
# pytest-compatible tests (run via `pytest tests/`)
# ---------------------------------------------------------------------------

def test_optimize_team_returns_all_keys():
    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    xi_ids, bench_ids = _get_valid_player_ids(engine)
    context = {
        "current_gameweek": 10,
        "bank_money": 1.5,
        "free_transfers": 2,
        "chips_available": ["wildcard", "free_hit", "bench_boost", "triple_captain"],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    result = engine.optimize_team(context)
    for key in REQUIRED_KEYS:
        assert key in result, f"Missing key: {key}"


def test_top_captains_non_empty():
    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    xi_ids, bench_ids = _get_valid_player_ids(engine)
    context = {
        "current_gameweek": 10,
        "bank_money": 0.0,
        "free_transfers": 1,
        "chips_available": [],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    result = engine.optimize_team(context)
    assert len(result["top_captains"]) > 0


def test_team_score_distribution_sums_to_one():
    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    xi_ids, bench_ids = _get_valid_player_ids(engine)
    context = {
        "current_gameweek": 10,
        "bank_money": 0.0,
        "free_transfers": 1,
        "chips_available": [],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    result = engine.optimize_team(context)
    dist = result["team_score_distribution"]["distribution"]
    total = sum(dist.values())
    assert abs(total - 1.0) < 0.02, f"Distribution sums to {total}"


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_decision_engine.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  FPLDecisionEngine — Live Integration Test")
    print("=" * 60)

    # 1. Instantiate engine
    print("\n[1] Loading engine (model + live data)…")
    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    player_count = len(engine.players)
    print(f"    Model loaded: {type(engine.model).__name__}")
    print(f"    Live players: {player_count}")

    # 2. Build context with real player IDs
    xi_ids, bench_ids = _get_valid_player_ids(engine)
    context = {
        "current_gameweek": 10,
        "bank_money": 1.5,
        "free_transfers": 2,
        "chips_available": ["wildcard", "free_hit", "bench_boost", "triple_captain"],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    print("\n[2] Context:")
    print(f"    XI IDs   : {xi_ids}")
    print(f"    Bench IDs: {bench_ids}")
    print(f"    Bank: £{context['bank_money']}m  FT: {context['free_transfers']}")

    # 3. Run optimize_team
    print("\n[3] Running optimize_team()…")
    result = engine.optimize_team(context)

    # 4. Verify all required keys
    print("\n[4] Checking required keys…")
    missing = [k for k in REQUIRED_KEYS if k not in result]
    if missing:
        print(f"    FAIL — missing: {missing}")
        return False
    print(f"    PASS — all {len(REQUIRED_KEYS)} keys present")

    # 5. Team projection
    proj = result["team_projection"]
    print("\n[5] Team Projection:")
    print(f"    Gameweek         : GW{proj['gameweek']}")
    print(f"    XI adjusted pts  : {proj['xi_adjusted_points']}")
    print(f"    Bank             : £{proj['bank']}m")
    print(f"    Free transfers   : {proj['free_transfers']}")

    # 6. Top captains
    captains = result["top_captains"]
    print(f"\n[6] Top Captains ({len(captains)}):")
    for c in captains[:3]:
        print(f"    {c['name']:20s}  adj: {c['adjusted_points']:6.2f}  conf: {c.get('confidence', 'N/A')}")

    # 7. Transfer plan
    tp = result["transfer_plan"]
    print("\n[7] Transfer Plan:")
    print(f"    Out  : {tp.get('transfer_out', 'N/A')}")
    print(f"    In   : {tp.get('transfer_in', 'N/A')}")
    print(f"    Gain : {tp.get('predicted_gain', 'N/A')}")
    print(f"    Decision: {tp.get('action', {}).get('decision', 'N/A')}")

    # 8. Chip recommendation
    chip = result["chip_recommendation"]
    print("\n[8] Chip Recommendation:")
    print(f"    Chip   : {chip.get('recommended_chip', 'None')}")
    print(f"    Reason : {chip.get('reason', '')}")

    # 9. Monte Carlo distribution
    dist = result["team_score_distribution"]
    print("\n[9] Monte Carlo Distribution:")
    print(f"    Expected : {dist['expected_points']} pts")
    print(f"    Median   : {dist['median_points']} pts")
    print(f"    Std Dev  : ±{dist['std_dev']}")
    total_prob = sum(dist["distribution"].values())
    print(f"    Dist sum : {total_prob:.4f}")
    if abs(total_prob - 1.0) > 0.02:
        print("    FAIL — distribution does not sum to ~1.0")
        return False
    print("    PASS")

    # 10. Captain risk profile
    crp = result["captain_risk_profile"]
    if crp:
        print("\n[10] Captain Risk Profile:")
        print(f"    Name           : {crp['name']}")
        print(f"    Expected pts   : {crp['expected_points']}")
        print(f"    Haul prob      : {crp['probability_haul']*100:.1f}%")
        print(f"    Blank prob     : {crp['probability_blank']*100:.1f}%")

    # 11. Explanations
    print("\n[11] Explanations:")
    for e in result["explanations"]:
        print(f"    • {e}")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
