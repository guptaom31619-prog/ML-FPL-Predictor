import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from decision_engine import FPLDecisionEngine
from live_data_service import LiveDataService

MODEL_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "model.pkl")

SQUAD_RULES = {"GK": 2, "DEF": 5, "MID": 5, "FWD": 3}
XI_PICK     = {"GK": 1, "DEF": 4, "MID": 4, "FWD": 2}


def _build_random_squad(players_df, seed=42):
    """Pick a valid 15-player squad from live data, respecting position limits."""
    rng = random.Random(seed)
    by_pos = {}
    for _, row in players_df.iterrows():
        pos = row["position"]
        by_pos.setdefault(pos, []).append(row)

    squad, xi_ids, bench_ids = [], [], []
    for pos, count in SQUAD_RULES.items():
        pool = by_pos.get(pos, [])
        rng.shuffle(pool)
        picked = pool[:count]
        xi_count = XI_PICK[pos]
        for i, p in enumerate(picked):
            pid = int(p["player_id"])
            squad.append(p)
            if i < xi_count:
                xi_ids.append(pid)
            else:
                bench_ids.append(pid)

    return squad, xi_ids, bench_ids


# ---------------------------------------------------------------------------
# pytest-compatible test (run via `pytest tests/`)
# ---------------------------------------------------------------------------

def test_full_pipeline_no_errors():
    service = LiveDataService()
    df, gw = service.fetch_players()
    assert len(df) > 100

    _, xi_ids, bench_ids = _build_random_squad(df)
    assert len(xi_ids) == 11
    assert len(bench_ids) == 4

    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    result = engine.optimize_team({
        "current_gameweek": gw or 1,
        "bank_money": 0.0,
        "free_transfers": 1,
        "chips_available": ["bench_boost", "triple_captain", "free_hit", "wildcard"],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    })
    assert "team_projection" in result
    assert "top_captains" in result
    assert "team_score_distribution" in result


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_full_system.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  Full System — End-to-End Integration Test")
    print("=" * 60)

    # ── Step 1: Fetch live players ──
    print("\n[1] Fetching live player data…")
    service = LiveDataService()
    df, gw = service.fetch_players()
    print(f"    GW{gw} — {len(df)} players fetched")
    if len(df) < 100:
        print("    FAIL — too few players")
        return False

    # ── Step 2: Build random valid squad ──
    print("\n[2] Building random 15-player squad…")
    squad, xi_ids, bench_ids = _build_random_squad(df)
    print(f"    Starting XI ({len(xi_ids)}): {xi_ids}")
    print(f"    Bench ({len(bench_ids)})     : {bench_ids}")

    print("\n    XI players:")
    for pid in xi_ids:
        row = df[df["player_id"] == pid].iloc[0]
        print(f"      {row['name']:20s} {row['position']}  £{row['price']:.1f}m")
    print("    Bench players:")
    for pid in bench_ids:
        row = df[df["player_id"] == pid].iloc[0]
        print(f"      {row['name']:20s} {row['position']}  £{row['price']:.1f}m")

    # ── Step 3: Run decision engine ──
    print("\n[3] Running FPLDecisionEngine.optimize_team()…")
    engine = FPLDecisionEngine(model_path=MODEL_PATH)
    context = {
        "current_gameweek": gw or 1,
        "bank_money": 0.0,
        "free_transfers": 1,
        "chips_available": ["bench_boost", "triple_captain", "free_hit", "wildcard"],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    result = engine.optimize_team(context)
    print("    Done — response received")

    # ── Step 4: Team Projection ──
    proj = result["team_projection"]
    print("\n[4] Team Projection:")
    print(f"    Gameweek        : GW{proj['gameweek']}")
    print(f"    XI adjusted pts : {proj['xi_adjusted_points']}")
    print(f"    Bank            : £{proj['bank']}m")
    print(f"    Free transfers  : {proj['free_transfers']}")

    # ── Step 5: Captain ──
    captains = result["top_captains"]
    print("\n[5] Captain Rankings (top 3):")
    for i, c in enumerate(captains[:3], 1):
        print(f"    {i}. {c['name']:20s}  adj: {c['adjusted_points']:.2f}  "
              f"conf: {c.get('confidence', 0):.2f}  "
              f"games: {c.get('games_in_next_gw', '?')}")

    # ── Step 6: Transfer Suggestion ──
    tp = result["transfer_plan"]
    print("\n[6] Transfer Suggestion:")
    print(f"    Out      : {tp.get('transfer_out', 'N/A')} "
          f"({tp.get('transfer_out_points', 0):.1f} pts)")
    print(f"    In       : {tp.get('transfer_in', 'N/A')} "
          f"({tp.get('transfer_in_points', 0):.1f} pts)")
    print(f"    Gain     : +{tp.get('predicted_gain', 0):.1f} pts")
    action = tp.get("action", {})
    print(f"    Decision : {action.get('decision', 'N/A')}")
    print(f"    Reason   : {action.get('reason', '')}")

    # ── Step 7: Chip Recommendation ──
    chip = result["chip_recommendation"]
    print("\n[7] Chip Recommendation:")
    print(f"    Chip   : {chip.get('recommended_chip') or 'None'}")
    print(f"    Reason : {chip.get('reason', '')}")

    # ── Step 8: Monte Carlo Distribution ──
    dist = result["team_score_distribution"]
    print("\n[8] Monte Carlo Distribution:")
    print(f"    Expected : {dist['expected_points']} pts")
    print(f"    Median   : {dist['median_points']} pts")
    print(f"    Range    : {dist['min_points']} – {dist['max_points']}")
    print(f"    Std Dev  : ±{dist['std_dev']}")
    print("    Buckets:")
    for bucket, prob in dist["distribution"].items():
        bar = "█" * int(prob * 40)
        print(f"      {bucket:>8s} : {prob*100:5.1f}%  {bar}")

    total_prob = sum(dist["distribution"].values())
    if abs(total_prob - 1.0) > 0.02:
        print(f"    FAIL — distribution sums to {total_prob:.4f}")
        return False

    # ── Step 9: Captain Risk Profile ──
    crp = result.get("captain_risk_profile")
    if crp:
        print("\n[9] Captain Risk Profile:")
        print(f"    Name         : {crp['name']}")
        print(f"    Expected pts : {crp['expected_points']}")
        print(f"    Haul prob    : {crp['probability_haul']*100:.1f}%")
        print(f"    Blank prob   : {crp['probability_blank']*100:.1f}%")

    # ── Step 10: Confidence Scores ──
    preds = result.get("player_predictions", [])
    starters = [p for p in preds if p.get("role") == "starting"]
    print("\n[10] Prediction Confidence (Starting XI):")
    for p in sorted(starters, key=lambda x: x.get("confidence", 0), reverse=True):
        conf = p.get("confidence", 0)
        bar = "▓" * int(conf * 20)
        status_icon = "✓" if p.get("status") == "a" else "⚠"
        print(f"    {status_icon} {p['name']:20s}  "
              f"adj: {p.get('adjusted_points', 0):6.1f}  "
              f"conf: {conf:.0%}  {bar}")

    # ── Step 11: Explanations ──
    print("\n[11] Explanations:")
    for e in result.get("explanations", []):
        print(f"    • {e}")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED — FULL PIPELINE WORKING")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
