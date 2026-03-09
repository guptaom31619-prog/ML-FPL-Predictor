import os
import sys
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd

from live_data_service import LiveDataService


def _mock_bootstrap_payload():
    return {
        "events": [
            {"id": 28, "is_current": False},
            {"id": 29, "is_current": True},
            {"id": 30, "is_current": False},
        ],
        "teams": [
            {"id": 13, "name": "Man City", "short_name": "MCI"},
            {"id": 14, "name": "Liverpool", "short_name": "LIV"},
        ],
        "elements": [
            {
                "id": 1, "web_name": "Salah", "team": 14, "element_type": 3,
                "now_cost": 130, "code": 118748, "minutes": 2340,
                "goals_scored": 18, "assists": 10, "form": "8.2",
                "total_points": 195,
                "influence": "1200.0", "creativity": "900.0",
                "threat": "1100.0", "ict_index": "320.0",
                "status": "a", "chance_of_playing_next_round": None,
                "news": "", "cost_change_event": 0,
                "clean_sheets": 10, "saves": 0,
                "tackles": 15, "clearances_blocks_interceptions": 5,
            },
            {
                "id": 2, "web_name": "Haaland", "team": 13, "element_type": 4,
                "now_cost": 145, "code": 401535, "minutes": 2500,
                "goals_scored": 25, "assists": 5, "form": "9.0",
                "total_points": 210,
                "influence": "1400.0", "creativity": "500.0",
                "threat": "1600.0", "ict_index": "450.0",
                "status": "a", "chance_of_playing_next_round": 100,
                "news": "", "cost_change_event": 1,
                "clean_sheets": 5, "saves": 0,
                "tackles": 8, "clearances_blocks_interceptions": 3,
            },
        ],
    }


def _mock_fixtures_payload():
    return [
        {
            "id": 1, "event": 29, "finished": False,
            "team_h": 14, "team_a": 13,
            "team_h_difficulty": 3, "team_a_difficulty": 4,
        },
        {
            "id": 2, "event": 30, "finished": False,
            "team_h": 13, "team_a": 14,
            "team_h_difficulty": 2, "team_a_difficulty": 4,
        },
    ]


@patch("live_data_service.requests.get")
def test_fetch_players_returns_dataframe(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_bootstrap_payload()
    mock_get.return_value = mock_resp

    service = LiveDataService()
    df, gw = service.fetch_players()

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert gw == 29


@patch("live_data_service.requests.get")
def test_fetch_players_price_conversion(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_bootstrap_payload()
    mock_get.return_value = mock_resp

    service = LiveDataService()
    df, _ = service.fetch_players()

    assert df.loc[df["player_id"] == 1, "price"].iloc[0] == 13.0
    assert df.loc[df["player_id"] == 2, "price"].iloc[0] == 14.5


@patch("live_data_service.requests.get")
def test_fetch_players_position_mapping(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_bootstrap_payload()
    mock_get.return_value = mock_resp

    service = LiveDataService()
    df, _ = service.fetch_players()

    assert df.loc[df["player_id"] == 1, "position"].iloc[0] == "MID"
    assert df.loc[df["player_id"] == 2, "position"].iloc[0] == "FWD"


@patch("live_data_service.requests.get")
def test_fetch_fixtures_structure(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_fixtures_payload()
    mock_get.return_value = mock_resp

    service = LiveDataService()
    fixtures = service.fetch_fixtures(current_gameweek=29)

    assert isinstance(fixtures, dict)
    for team_id, upcoming in fixtures.items():
        assert isinstance(upcoming, list)
        for f in upcoming:
            assert "gameweek" in f
            assert "difficulty" in f
            assert "is_home" in f
            assert "opponent" in f


@patch("live_data_service.requests.get")
def test_detect_gameweek_change_no_trainer(mock_get, capsys):
    service = LiveDataService(trainer=None)
    df = pd.DataFrame([{"player_id": 1, "total_points": 10}])
    # Should not raise even without a trainer
    service.detect_gameweek_change(28, 29, df)


@patch("live_data_service.requests.get")
def test_detect_gameweek_change_triggers_trainer(mock_get):
    mock_trainer = MagicMock()
    mock_trainer.update_model.return_value = {"rows_trained": 2, "model_path": "sgd.pkl"}

    service = LiveDataService(trainer=mock_trainer)
    df = pd.DataFrame([{"player_id": 1, "total_points": 10}])
    service.detect_gameweek_change(28, 29, df)

    mock_trainer.update_model.assert_called_once_with(df)


@patch("live_data_service.requests.get")
def test_detect_gameweek_change_no_trigger_same_gw(mock_get):
    mock_trainer = MagicMock()
    service = LiveDataService(trainer=mock_trainer)
    df = pd.DataFrame([{"player_id": 1, "total_points": 10}])
    service.detect_gameweek_change(29, 29, df)

    mock_trainer.update_model.assert_not_called()


# ---------------------------------------------------------------------------
# Live integration test — runs against the real FPL API
# Usage: python backend/tests/test_live_data_service.py
# ---------------------------------------------------------------------------

REQUIRED_COLUMNS = [
    "player_id", "name", "team", "position", "price",
    "minutes", "goals_scored", "assists", "form",
    "status", "chance_of_playing_next_round",
]
VALID_POSITIONS = {"GK", "DEF", "MID", "FWD"}


def _live_test():
    print("=" * 60)
    print("  LiveDataService — Live Integration Test")
    print("=" * 60)

    service = LiveDataService()

    # 1. Fetch players
    print("\n[1] Fetching players from FPL API…")
    df, gameweek = service.fetch_players()
    print(f"    Current gameweek : GW{gameweek}")
    print(f"    Dataset shape    : {df.shape}")

    # 2. Required columns
    print("\n[2] Checking required columns…")
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        print(f"    FAIL — missing columns: {missing}")
        return False
    print(f"    PASS — all {len(REQUIRED_COLUMNS)} columns present")

    # 3. Price range
    print("\n[3] Checking price range (3.5–15.5)…")
    min_price = df["price"].min()
    max_price = df["price"].max()
    print(f"    Min: £{min_price}m  Max: £{max_price}m")
    if min_price < 3.0 or max_price > 16.0:
        print("    WARN — prices outside expected range")
    else:
        print("    PASS")

    # 4. Valid positions
    print("\n[4] Checking positions…")
    positions = set(df["position"].unique())
    if not positions.issubset(VALID_POSITIONS):
        print(f"    FAIL — unexpected positions: {positions - VALID_POSITIONS}")
        return False
    pos_counts = df["position"].value_counts().to_dict()
    for p in ["GK", "DEF", "MID", "FWD"]:
        print(f"    {p}: {pos_counts.get(p, 0)} players")
    print("    PASS")

    # 5. First 5 rows
    print("\n[5] First 5 players:")
    cols = ["player_id", "name", "position", "team", "price", "form", "total_points", "status"]
    print(df[cols].head(5).to_string(index=False))

    # 6. Injury / doubtful stats
    print("\n[6] Availability breakdown:")
    status_counts = df["status"].value_counts().to_dict()
    available = status_counts.get("a", 0)
    injured   = status_counts.get("i", 0)
    doubtful  = status_counts.get("d", 0)
    suspended = status_counts.get("s", 0)
    unavail   = status_counts.get("u", 0)
    not_avail = status_counts.get("n", 0)
    print(f"    Available  (a) : {available}")
    print(f"    Injured    (i) : {injured}")
    print(f"    Doubtful   (d) : {doubtful}")
    print(f"    Suspended  (s) : {suspended}")
    print(f"    Unavailable(u) : {unavail}")
    print(f"    Not known  (n) : {not_avail}")

    # 7. Fixtures
    print("\n[7] Fetching fixtures…")
    fixtures = service.fetch_fixtures(current_gameweek=gameweek)
    print(f"    Teams with fixtures: {len(fixtures)}")
    sample_team = next(iter(fixtures))
    sample_fixtures = fixtures[sample_team]
    print(f"    Team {sample_team} next {len(sample_fixtures)} fixtures:")
    for f in sample_fixtures:
        venue = "H" if f["is_home"] else "A"
        print(f"      GW{f['gameweek']} vs Team {f['opponent']} ({venue}) — difficulty {f['difficulty']}")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
