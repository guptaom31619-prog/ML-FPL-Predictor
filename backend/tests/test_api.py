import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import requests

BASE_URL = "http://127.0.0.1:8000"

OPTIMIZE_EXPECTED_KEYS = [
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


def _get_real_ids():
    """Fetch live player list and pick valid XI + bench IDs."""
    resp = requests.get(f"{BASE_URL}/players", timeout=10)
    resp.raise_for_status()
    players = resp.json()
    positions = {"GK": [], "DEF": [], "MID": [], "FWD": []}
    for p in players:
        pos = p.get("position")
        if pos in positions:
            positions[pos].append(p["player_id"])

    xi = (
        positions["GK"][:1]
        + positions["DEF"][:4]
        + positions["MID"][:4]
        + positions["FWD"][:2]
    )
    bench = (
        positions["GK"][1:2]
        + positions["DEF"][4:5]
        + positions["MID"][4:5]
        + positions["FWD"][2:3]
    )
    return xi, bench


# ---------------------------------------------------------------------------
# pytest-compatible tests (require running server)
# ---------------------------------------------------------------------------

def test_health():
    resp = requests.get(f"{BASE_URL}/health", timeout=5)
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_get_players():
    resp = requests.get(f"{BASE_URL}/players", timeout=10)
    assert resp.status_code == 200
    data = resp.json()
    assert isinstance(data, list)
    assert len(data) > 100


def test_optimize_team_keys():
    xi, bench = _get_real_ids()
    payload = {
        "current_gameweek": 10,
        "bank_money": 1.5,
        "free_transfers": 2,
        "chips_available": ["wildcard", "free_hit"],
        "starting_xi": xi,
        "bench": bench,
    }
    resp = requests.post(f"{BASE_URL}/optimize-team", json=payload, timeout=30)
    assert resp.status_code == 200
    data = resp.json()
    for key in OPTIMIZE_EXPECTED_KEYS:
        assert key in data, f"Missing key: {key}"


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_api.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  FastAPI Endpoints — Live Integration Test")
    print("=" * 60)

    # 1. Health check
    print("\n[1] GET /health")
    resp = requests.get(f"{BASE_URL}/health", timeout=5)
    print(f"    Status: {resp.status_code}")
    print(f"    Body  : {resp.json()}")
    if resp.status_code != 200:
        print("    FAIL")
        return False
    print("    PASS")

    # 2. GET /players
    print("\n[2] GET /players")
    resp = requests.get(f"{BASE_URL}/players", timeout=10)
    players = resp.json()
    print(f"    Status : {resp.status_code}")
    print(f"    Players: {len(players)}")
    print(f"    Sample : {players[0]['name']} ({players[0]['position']}) £{players[0]['price']}m")
    if resp.status_code != 200 or len(players) < 100:
        print("    FAIL")
        return False
    print("    PASS")

    # 3. Build valid payload from live IDs
    xi_ids, bench_ids = _get_real_ids()
    payload = {
        "current_gameweek": 10,
        "bank_money": 1.5,
        "free_transfers": 2,
        "chips_available": ["wildcard", "free_hit"],
        "starting_xi": xi_ids,
        "bench": bench_ids,
    }
    print("\n[3] POST /optimize-team")
    print(f"    XI IDs    : {xi_ids}")
    print(f"    Bench IDs : {bench_ids}")

    resp = requests.post(f"{BASE_URL}/optimize-team", json=payload, timeout=30)
    print(f"    Status    : {resp.status_code}")
    if resp.status_code != 200:
        print(f"    Error: {resp.text}")
        return False

    data = resp.json()

    # 4. Verify keys
    print("\n[4] Checking response keys…")
    missing = [k for k in OPTIMIZE_EXPECTED_KEYS if k not in data]
    if missing:
        print(f"    FAIL — missing: {missing}")
        return False
    print(f"    PASS — all {len(OPTIMIZE_EXPECTED_KEYS)} keys present")

    # 5. Print highlights
    proj = data["team_projection"]
    print("\n[5] Response highlights:")
    print(f"    Gameweek       : GW{proj['gameweek']}")
    print(f"    XI adj pts     : {proj['xi_adjusted_points']}")
    print(f"    Captain        : {data['top_captains'][0]['name'] if data['top_captains'] else 'N/A'}")
    print(f"    Transfer out   : {data['transfer_plan'].get('transfer_out', 'N/A')}")
    print(f"    Transfer in    : {data['transfer_plan'].get('transfer_in', 'N/A')}")
    print(f"    Chip           : {data['chip_recommendation'].get('recommended_chip', 'None')}")
    print(f"    MC expected    : {data['team_score_distribution']['expected_points']} pts")
    print(f"    Explanations   : {len(data['explanations'])}")

    # 6. Print full JSON (truncated)
    print("\n[6] Full response (team_projection + chip):")
    subset = {
        "team_projection": data["team_projection"],
        "chip_recommendation": data["chip_recommendation"],
    }
    print(json.dumps(subset, indent=2))

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
