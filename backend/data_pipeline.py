import pandas as pd
import requests

FPL_API_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
FIXTURES_API_URL = "https://fantasy.premierleague.com/api/fixtures/"

POSITION_MAP = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

RAW_FIELDS = [
    "id", "web_name", "team", "element_type", "now_cost",
    "minutes", "goals_scored", "assists", "clean_sheets",
    "goals_conceded", "saves", "form", "total_points",
    "influence", "creativity", "threat", "ict_index",
    "status", "chance_of_playing_next_round", "news",
    "cost_change_event", "cost_change_start",
    "tackles", "clearances_blocks_interceptions",
]

OUTPUT_COLUMNS = [
    "player_id", "name", "team", "position", "price",
    "minutes", "goals_scored", "assists", "form", "total_points",
    "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "tackles", "clearances_blocks_interceptions", "defensive_contributions",
    "fixture_difficulty", "games_in_next_gw", "home_or_away", "is_home",
    "status", "chance_of_playing_next_round", "news",
    "price_change_event", "price_change_start",
]

OUTPUT_PATH = "players_dataset.csv"


def fetch_fpl_data() -> dict:
    response = requests.get(FPL_API_URL, timeout=10)
    response.raise_for_status()
    return response.json()


def fetch_fixtures() -> pd.DataFrame:
    response = requests.get(FIXTURES_API_URL, timeout=10)
    response.raise_for_status()
    fixtures = response.json()

    df = pd.DataFrame(fixtures)[[
        "event", "team_h", "team_a",
        "team_h_difficulty", "team_a_difficulty", "finished",
    ]]
    return df.dropna(subset=["event"])


def get_next_gameweek(fixtures: pd.DataFrame) -> int:
    unfinished = fixtures[~fixtures["finished"]]
    if unfinished.empty:
        return int(fixtures["event"].max())
    return int(unfinished["event"].min())


def build_fixture_features(fixtures: pd.DataFrame) -> pd.DataFrame:
    """
    For each team, compute fixture_difficulty, games_in_next_gw, home_or_away
    from the next upcoming gameweek.
    Returns a DataFrame indexed by team id.
    """
    next_gw = get_next_gameweek(fixtures)
    gw_fixtures = fixtures[fixtures["event"] == next_gw].copy()

    records: dict[int, list[dict]] = {}

    for _, row in gw_fixtures.iterrows():
        home_team = int(row["team_h"])
        away_team = int(row["team_a"])

        records.setdefault(home_team, []).append({
            "fixture_difficulty": int(row["team_h_difficulty"]),
            "home_or_away": "H",
        })
        records.setdefault(away_team, []).append({
            "fixture_difficulty": int(row["team_a_difficulty"]),
            "home_or_away": "A",
        })

    rows = []
    for team_id, team_fixtures in records.items():
        games = len(team_fixtures)
        # For double gameweeks use average difficulty; for single use as-is
        avg_difficulty = round(
            sum(f["fixture_difficulty"] for f in team_fixtures) / games, 1
        )
        home_or_away = "/".join(f["home_or_away"] for f in team_fixtures)
        rows.append({
            "team": team_id,
            "fixture_difficulty": avg_difficulty,
            "games_in_next_gw": games,
            "home_or_away": home_or_away,
        })

    return pd.DataFrame(rows)


def build_features(raw_data: dict) -> pd.DataFrame:
    players = raw_data["elements"]
    df = pd.DataFrame(players)[RAW_FIELDS]

    df = df.rename(columns={"id": "player_id", "web_name": "name", "now_cost": "price"})

    df["price"] = df["price"] / 10

    numeric_cols = [
        "price", "minutes", "goals_scored", "assists", "clean_sheets",
        "goals_conceded", "saves", "total_points",
        "form", "influence", "creativity", "threat", "ict_index",
    ]
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce")

    df["points_per_minute"] = (
        df["total_points"] / df["minutes"].replace(0, float("nan"))
    ).fillna(0)
    df["goal_involvement"] = df["goals_scored"] + df["assists"]

    df["tackles"] = pd.to_numeric(df["tackles"], errors="coerce").fillna(0).astype(int)
    df["clearances_blocks_interceptions"] = pd.to_numeric(
        df["clearances_blocks_interceptions"], errors="coerce"
    ).fillna(0).astype(int)
    df["defensive_contributions"] = df["tackles"] + df["clearances_blocks_interceptions"]

    df["position"] = df["element_type"].map(POSITION_MAP)

    df["status"] = df["status"].fillna("a")
    df["chance_of_playing_next_round"] = pd.to_numeric(
        df["chance_of_playing_next_round"], errors="coerce"
    ).fillna(100)
    df["news"] = df["news"].fillna("")

    # Price change columns: FPL returns values in tenths (e.g. 1 = £0.1m)
    df["price_change_event"] = pd.to_numeric(df["cost_change_event"], errors="coerce").fillna(0) / 10
    df["price_change_start"] = pd.to_numeric(df["cost_change_start"], errors="coerce").fillna(0) / 10

    return df


def merge_fixture_data(players: pd.DataFrame, fixture_features: pd.DataFrame) -> pd.DataFrame:
    merged = players.merge(fixture_features, on="team", how="left")
    merged["fixture_difficulty"] = merged["fixture_difficulty"].fillna(-1)
    merged["games_in_next_gw"] = merged["games_in_next_gw"].fillna(0).astype(int)
    merged["home_or_away"] = merged["home_or_away"].fillna("BGW")
    merged["is_home"] = merged["home_or_away"].map(
        lambda v: 1 if v == "H" else (0 if v == "A" else -1)
    )
    return merged[OUTPUT_COLUMNS]


def save_dataset(df: pd.DataFrame, path: str = OUTPUT_PATH) -> None:
    df.to_csv(path, index=False)
    print(f"Dataset saved to {path}")


def main() -> None:
    print("Fetching FPL bootstrap data...")
    raw_data = fetch_fpl_data()

    print("Fetching fixtures...")
    fixtures = fetch_fixtures()
    next_gw = get_next_gameweek(fixtures)
    print(f"Next gameweek: GW{next_gw}")

    print("Building player features...")
    players_df = build_features(raw_data)

    print("Building fixture features...")
    fixture_features = build_fixture_features(fixtures)

    print("Merging datasets...")
    df = merge_fixture_data(players_df, fixture_features)

    double_gw_teams = fixture_features[fixture_features["games_in_next_gw"] == 2]["team"].nunique()
    all_teams = players_df["team"].nunique()
    fixture_teams = fixture_features["team"].nunique()
    blank_gw_teams = all_teams - fixture_teams

    unavailable = (df["status"] != "a").sum()
    doubtful = (df["chance_of_playing_next_round"] < 75).sum()

    print(f"\nPlayers loaded:         {len(df)}")
    print(f"Double gameweek teams:  {double_gw_teams}")
    print(f"Blank gameweek teams:   {blank_gw_teams}")
    print(f"Unavailable players:    {unavailable}")
    print(f"Doubtful players:       {doubtful}")
    print(f"Dataset shape:          {df.shape}")

    save_dataset(df)


if __name__ == "__main__":
    main()
