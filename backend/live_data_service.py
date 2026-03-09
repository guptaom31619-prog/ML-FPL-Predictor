import logging
import threading
from typing import TYPE_CHECKING

import pandas as pd
import requests

if TYPE_CHECKING:
    from incremental_trainer import IncrementalTrainer

FPL_API_URL      = "https://fantasy.premierleague.com/api/bootstrap-static/"
FIXTURES_API_URL = "https://fantasy.premierleague.com/api/fixtures/"
REFRESH_INTERVAL_SECONDS = 600  # 10 minutes
NEXT_FIXTURES_COUNT = 5

POSITION_MAP = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

RAW_FIELDS = [
    "id", "web_name", "team", "element_type", "now_cost", "code",
    "minutes", "goals_scored", "assists", "form", "total_points",
    "influence", "creativity", "threat", "ict_index",
    "status", "chance_of_playing_next_round", "news", "cost_change_event",
    "clean_sheets", "saves", "tackles", "clearances_blocks_interceptions",
]

logger = logging.getLogger(__name__)


class LiveDataService:
    def __init__(self, trainer: "IncrementalTrainer | None" = None) -> None:
        self.players_df: pd.DataFrame | None = None
        self.current_gameweek: int | None = None
        self.fixtures: dict[int, list[dict]] | None = None  # keyed by team_id
        self._events: list[dict] = []
        self._teams_map: dict[int, dict[str, str]] = {}
        self._trainer = trainer
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def get_players(self) -> pd.DataFrame | None:
        """Thread-safe read of the cached DataFrame."""
        with self._lock:
            return self.players_df

    def get_current_gameweek(self) -> int | None:
        """Thread-safe read of the current gameweek."""
        with self._lock:
            return self.current_gameweek

    def get_fixtures(self) -> dict[int, list[dict]] | None:
        """Thread-safe read of the next-fixtures map (team_id → list of fixtures)."""
        with self._lock:
            return self.fixtures

    def get_events(self) -> list[dict]:
        with self._lock:
            return list(self._events)

    def get_teams_map(self) -> dict[int, dict[str, str]]:
        with self._lock:
            return dict(self._teams_map)

    def start_auto_refresh(self) -> None:
        """Fetch immediately, then refresh every 10 minutes in the background."""
        if self._thread and self._thread.is_alive():
            return

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._refresh_loop,
            name="LiveDataRefresh",
            daemon=True,
        )
        self._thread.start()
        logger.info("LiveDataService auto-refresh started (interval=%ds).", REFRESH_INTERVAL_SECONDS)

    def stop_auto_refresh(self) -> None:
        """Signal the background thread to stop."""
        self._stop_event.set()

    def _refresh_loop(self) -> None:
        while not self._stop_event.is_set():
            self._safe_refresh()
            self._stop_event.wait(timeout=REFRESH_INTERVAL_SECONDS)

    def _safe_refresh(self) -> None:
        try:
            df, gameweek = self.fetch_players()
            fixtures = self.fetch_fixtures(current_gameweek=gameweek)

            with self._lock:
                previous_gameweek = self.current_gameweek
                self.players_df = df
                self.current_gameweek = gameweek
                self.fixtures = fixtures

            logger.info(
                "LiveDataService cache updated (%d players, GW%s, %d teams with fixtures).",
                len(df),
                gameweek,
                len(fixtures),
            )

            self.detect_gameweek_change(previous_gameweek, gameweek, df)

        except Exception as exc:
            logger.error("LiveDataService refresh failed: %s", exc)

    def detect_gameweek_change(
        self,
        previous_gw: int | None,
        current_gw: int | None,
        players_df: pd.DataFrame,
    ) -> None:
        """
        Detect a gameweek transition and trigger an incremental model update.

        Called automatically by _safe_refresh after every poll. If no trainer
        was injected, the detection still runs but the update step is skipped.
        """
        if previous_gw is None or current_gw is None:
            return

        if current_gw <= previous_gw:
            return

        logger.info(
            "Gameweek change detected: GW%d → GW%d. Triggering incremental update.",
            previous_gw,
            current_gw,
        )

        if self._trainer is None:
            logger.warning(
                "No IncrementalTrainer attached — skipping model update for GW%d.", current_gw
            )
            return

        try:
            result = self._trainer.update_model(players_df)
            logger.info(
                "Incremental model updated for GW%d: %d rows trained, saved to %s.",
                current_gw,
                result["rows_trained"],
                result["model_path"],
            )
        except Exception as exc:
            logger.error("Incremental model update failed for GW%d: %s", current_gw, exc)

    def fetch_fixtures(
        self, current_gameweek: int | None = None
    ) -> dict[int, list[dict]]:
        """
        Fetch all unplayed fixtures and return the next NEXT_FIXTURES_COUNT
        fixtures per team, including difficulty and opponent.

        Returns:
            {
                team_id: [
                    {
                        "gameweek":   int,
                        "opponent":   int,   # opponent team_id
                        "difficulty": int,   # FPL difficulty rating (1-5)
                        "is_home":    bool,
                    },
                    ...
                ]
            }
        """
        response = requests.get(FIXTURES_API_URL, timeout=10)
        response.raise_for_status()
        all_fixtures: list[dict] = response.json()

        # Only upcoming fixtures (not yet finished)
        upcoming = [f for f in all_fixtures if not f.get("finished", True)]

        # If we know the current GW, filter to GW >= current
        if current_gameweek is not None:
            upcoming = [f for f in upcoming if (f.get("event") or 0) >= current_gameweek]

        # Sort by gameweek so we always pick the nearest fixtures first
        upcoming.sort(key=lambda f: f.get("event") or 999)

        team_fixtures: dict[int, list[dict]] = {}

        for fixture in upcoming:
            gw         = fixture.get("event")
            home_id    = fixture["team_h"]
            away_id    = fixture["team_a"]
            home_diff  = fixture.get("team_h_difficulty", 3)
            away_diff  = fixture.get("team_a_difficulty", 3)

            for team_id, opponent_id, difficulty, is_home in [
                (home_id, away_id, home_diff, True),
                (away_id, home_id, away_diff, False),
            ]:
                bucket = team_fixtures.setdefault(team_id, [])
                if len(bucket) < NEXT_FIXTURES_COUNT:
                    bucket.append({
                        "gameweek":   gw,
                        "opponent":   opponent_id,
                        "difficulty": difficulty,
                        "is_home":    is_home,
                    })

        return team_fixtures

    def fetch_player_history(self, player_id: int) -> list[dict]:
        """
        Fetch the last 5 gameweek scores for a single player.

        Returns a list of dicts (oldest → newest), each containing:
            {
                "gameweek":     int,
                "points":       int,
                "minutes":      int,
                "goals_scored": int,
                "assists":      int,
                "bonus":        int,
                "was_home":     bool,
                "opponent":     int,   # opponent team_id
            }
        """
        url = f"https://fantasy.premierleague.com/api/element-summary/{player_id}/"
        response = requests.get(url, timeout=10)
        response.raise_for_status()

        history: list[dict] = response.json().get("history", [])

        recent = history[-5:] if len(history) >= 5 else history

        return [
            {
                "gameweek":     entry.get("round"),
                "points":       entry.get("total_points", 0),
                "minutes":      entry.get("minutes", 0),
                "goals_scored": entry.get("goals_scored", 0),
                "assists":      entry.get("assists", 0),
                "bonus":        entry.get("bonus", 0),
                "was_home":     entry.get("was_home", False),
                "opponent":     entry.get("opponent_team"),
            }
            for entry in recent
        ]

    def fetch_players(self) -> tuple[pd.DataFrame, int | None]:
        response = requests.get(FPL_API_URL, timeout=10)
        response.raise_for_status()

        payload = response.json()
        elements = payload["elements"]

        events = payload.get("events", [])
        teams_raw = payload.get("teams", [])

        current_gameweek: int | None = None
        for event in events:
            if event.get("is_current"):
                current_gameweek = event["id"]
                break

        with self._lock:
            self._events = events
            self._teams_map = {
                t["id"]: {"name": t["name"], "short_name": t["short_name"]}
                for t in teams_raw
            }

        df = pd.DataFrame(elements)[RAW_FIELDS].copy()

        df.rename(columns={"id": "player_id", "web_name": "name"}, inplace=True)

        df["price"]    = df["now_cost"] / 10
        df["position"] = df["element_type"].map(POSITION_MAP)

        df["form"]       = pd.to_numeric(df["form"],       errors="coerce").fillna(0)
        df["influence"]  = pd.to_numeric(df["influence"],  errors="coerce").fillna(0)
        df["creativity"] = pd.to_numeric(df["creativity"], errors="coerce").fillna(0)
        df["threat"]     = pd.to_numeric(df["threat"],     errors="coerce").fillna(0)
        df["ict_index"]  = pd.to_numeric(df["ict_index"],  errors="coerce").fillna(0)
        df["chance_of_playing_next_round"] = (
            pd.to_numeric(df["chance_of_playing_next_round"], errors="coerce").fillna(100)
        )
        df["news"] = df["news"].fillna("")

        df["photo"] = df["code"].apply(
            lambda c: f"https://resources.premierleague.com/premierleague/photos/players/110x140/p{int(c)}.png"
            if pd.notna(c) else ""
        )

        short_name_map = {t["id"]: t["short_name"] for t in teams_raw}
        df["team_short"] = df["team"].map(short_name_map).fillna("")

        return df[[
            "player_id", "name", "team", "team_short", "position", "price", "code", "photo",
            "minutes", "goals_scored", "assists", "form", "total_points",
            "influence", "creativity", "threat", "ict_index",
            "status", "chance_of_playing_next_round", "news", "cost_change_event",
            "clean_sheets", "saves", "tackles", "clearances_blocks_interceptions",
        ]], current_gameweek
