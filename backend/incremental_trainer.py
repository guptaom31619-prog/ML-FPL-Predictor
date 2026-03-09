"""
IncrementalTrainer — online learning layer on top of the saved model.

Why SGDRegressor:
  XGBoost (the primary model) does not support partial_fit.
  SGDRegressor is a linear model that supports true online learning via
  partial_fit, making it suitable for lightweight gameweek-by-gameweek updates.

Usage pattern:
  - Full retrains (train_model.py / XGBoost) run weekly or between seasons.
  - IncrementalTrainer updates the SGD model after every new gameweek, giving
    fresh predictions without the cost of a full retrain.
"""

import logging
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import SGDRegressor
from sklearn.preprocessing import StandardScaler

FEATURES = [
    "price", "minutes_rolling", "goals_rolling", "assists_rolling",
    "clean_sheets_rolling", "saves_rolling",
    "form", "influence", "creativity", "threat", "ict_index",
    "points_per_minute", "goal_involvement",
    "defensive_contributions_rolling",
    "fixture_difficulty", "is_home",
]
TARGET = "next_gw_points"

logger = logging.getLogger(__name__)


class IncrementalTrainer:
    def __init__(
        self,
        model_path: str = "sgd_model.pkl",
        scaler_path: str = "sgd_scaler.pkl",
        dataset_path: str = "players_dataset.csv",
    ) -> None:
        self.model_path   = Path(model_path)
        self.scaler_path  = Path(scaler_path)
        self.dataset_path = Path(dataset_path)

        self.model, self.scaler = self._load_or_init()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_dataset(self) -> pd.DataFrame:
        """Load the full dataset from CSV, deriving any missing feature columns."""
        df = pd.read_csv(self.dataset_path)
        df = self._derive_features(df)
        df = df.dropna(subset=FEATURES + [TARGET])
        return df

    def append_new_data(self, new_rows: list[dict] | pd.DataFrame) -> pd.DataFrame:
        """
        Append new gameweek rows to the dataset CSV and return the updated DataFrame.

        Args:
            new_rows: list of dicts or a DataFrame whose columns include FEATURES + TARGET.

        Returns:
            The full updated DataFrame (existing + new rows).
        """
        incoming = (
            pd.DataFrame(new_rows) if not isinstance(new_rows, pd.DataFrame) else new_rows.copy()
        )
        incoming = self._derive_features(incoming)

        missing_cols = [c for c in FEATURES + [TARGET] if c not in incoming.columns]
        if missing_cols:
            raise ValueError(f"New data is missing required columns: {missing_cols}")

        if self.dataset_path.exists():
            existing = pd.read_csv(self.dataset_path)
            updated = pd.concat([existing, incoming], ignore_index=True)
        else:
            updated = incoming

        updated.to_csv(self.dataset_path, index=False)
        logger.info(
            "Dataset updated: %d existing + %d new = %d total rows.",
            len(updated) - len(incoming),
            len(incoming),
            len(updated),
        )
        return updated

    def update_model(self, new_data: list[dict] | pd.DataFrame) -> dict:
        """
        Incrementally update the SGD model with new gameweek data via partial_fit.

        Args:
            new_data: list of dicts or DataFrame containing FEATURES + TARGET.

        Returns:
            {"rows_trained": int, "model_path": str}
        """
        df = (
            pd.DataFrame(new_data) if not isinstance(new_data, pd.DataFrame) else new_data.copy()
        )
        df = self._derive_features(df)
        df = df.dropna(subset=FEATURES + [TARGET])

        if df.empty:
            raise ValueError("No valid rows after cleaning — model not updated.")

        X = df[FEATURES].values.astype(np.float64)
        y = df[TARGET].values.astype(np.float64)

        # Fit scaler on first call (partial_fit); update incrementally thereafter
        self.scaler.partial_fit(X)
        X_scaled = self.scaler.transform(X)

        self.model.partial_fit(X_scaled, y)

        self._save()
        logger.info("SGD model updated with %d rows and saved to %s.", len(df), self.model_path)

        return {"rows_trained": len(df), "model_path": str(self.model_path)}

    def generate_training_samples(
        self,
        player_stats: list[dict] | pd.DataFrame,
        gw_points: dict[int, int],
    ) -> pd.DataFrame:
        """
        Build a ready-to-train DataFrame from pre-GW player stats and their
        actual points scored in that gameweek.

        Args:
            player_stats:
                Pre-gameweek player data. Each row must include the FEATURES
                columns and a ``player_id`` field. Typically the snapshot
                captured from LiveDataService before the GW deadline.

            gw_points:
                Mapping of ``{player_id: points_scored}`` for the completed GW.
                Players not present in this dict are excluded from the output.

        Returns:
            DataFrame with all FEATURES columns plus ``total_points`` as the
            target, ready to pass directly to ``update_model()`` or
            ``append_new_data()``.

        Example:
            >>> stats = live_service.get_players()          # pre-GW snapshot
            >>> actuals = {302: 12, 427: 6, 233: 2, ...}   # from FPL history
            >>> samples = trainer.generate_training_samples(stats, actuals)
            >>> trainer.update_model(samples)
        """
        df = (
            pd.DataFrame(player_stats)
            if not isinstance(player_stats, pd.DataFrame)
            else player_stats.copy()
        )

        if "player_id" not in df.columns:
            raise ValueError("player_stats must contain a 'player_id' column.")

        # Attach actual points; drop players with no result recorded
        df[TARGET] = df["player_id"].map(gw_points)
        df = df.dropna(subset=[TARGET])
        df[TARGET] = df[TARGET].astype(int)

        # Derive any missing feature columns
        df = self._derive_features(df)

        missing = [c for c in FEATURES if c not in df.columns]
        if missing:
            raise ValueError(f"player_stats is missing required feature columns: {missing}")

        # Fill remaining NaNs with safe defaults before returning
        df[FEATURES] = df[FEATURES].fillna(0)

        logger.info(
            "Generated %d training samples from %d input rows (%d had no GW result).",
            len(df),
            len(player_stats) if not isinstance(player_stats, pd.DataFrame) else len(player_stats),
            (len(player_stats) if not isinstance(player_stats, pd.DataFrame) else len(player_stats)) - len(df),
        )

        return df[["player_id"] + FEATURES + [TARGET]].reset_index(drop=True)

    def predict(self, player_df: pd.DataFrame) -> np.ndarray:
        """Return incremental model predictions for a player DataFrame."""
        df = self._derive_features(player_df.copy())
        X = df[FEATURES].fillna(0).values.astype(np.float64)
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled).round(2)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _load_or_init(self) -> tuple[SGDRegressor, StandardScaler]:
        if self.model_path.exists() and self.scaler_path.exists():
            model  = joblib.load(self.model_path)
            scaler = joblib.load(self.scaler_path)
            logger.info("Loaded existing SGD model from %s.", self.model_path)
        else:
            model  = SGDRegressor(loss="huber", max_iter=1, warm_start=True, random_state=42)
            scaler = StandardScaler()
            logger.info("Initialised new SGDRegressor (no existing model found).")
        return model, scaler

    def _save(self) -> None:
        joblib.dump(self.model,  self.model_path)
        joblib.dump(self.scaler, self.scaler_path)

    @staticmethod
    def _derive_features(df: pd.DataFrame) -> pd.DataFrame:
        """Compute derived columns if they are missing from the input."""
        def _col(name: str) -> pd.Series:
            if name in df.columns:
                return pd.to_numeric(df[name], errors="coerce").fillna(0)
            return pd.Series(0, index=df.index, dtype=float)

        minutes  = _col("minutes")
        goals    = _col("goals_scored")
        assists  = _col("assists")
        total    = _col("total_points")
        clean    = _col("clean_sheets")
        saves    = _col("saves")
        tackles  = _col("tackles")
        cbi      = _col("clearances_blocks_interceptions")

        if "minutes_rolling" not in df.columns:
            df["minutes_rolling"] = minutes
        if "goals_rolling" not in df.columns:
            df["goals_rolling"] = goals
        if "assists_rolling" not in df.columns:
            df["assists_rolling"] = assists
        if "clean_sheets_rolling" not in df.columns:
            df["clean_sheets_rolling"] = clean
        if "saves_rolling" not in df.columns:
            df["saves_rolling"] = saves
        if "points_per_minute" not in df.columns:
            df["points_per_minute"] = (total / minutes.replace(0, np.nan)).fillna(0)
        if "goal_involvement" not in df.columns:
            df["goal_involvement"] = goals + assists
        if "defensive_contributions_rolling" not in df.columns:
            df["defensive_contributions_rolling"] = tackles + cbi
        if "is_home" not in df.columns and "home_or_away" in df.columns:
            df["is_home"] = df["home_or_away"].map(
                lambda v: 1 if v == "H" else (0 if v == "A" else -1)
            )
        if "fixture_difficulty" not in df.columns:
            df["fixture_difficulty"] = 3
        if "is_home" not in df.columns:
            df["is_home"] = 0

        for col in FEATURES:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(np.float64)
        return df


# ---------------------------------------------------------------------------
# CLI smoke test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    trainer = IncrementalTrainer()

    pre_gw_stats = [
        {
            "player_id": 1, "price": 12.5, "minutes_rolling": 85.0,
            "goals_rolling": 0.6, "assists_rolling": 0.2,
            "clean_sheets_rolling": 0.4, "saves_rolling": 0.0,
            "form": 7.2, "influence": 60.0, "creativity": 40.0,
            "threat": 80.0, "ict_index": 18.5,
            "points_per_minute": 0.08, "goal_involvement": 0.8,
            "defensive_contributions_rolling": 3.2,
            "fixture_difficulty": 2, "is_home": 1,
        },
        {
            "player_id": 2, "price": 6.0, "minutes_rolling": 70.0,
            "goals_rolling": 0.0, "assists_rolling": 0.4,
            "clean_sheets_rolling": 0.2, "saves_rolling": 0.0,
            "form": 4.8, "influence": 30.0, "creativity": 25.0,
            "threat": 20.0, "ict_index": 7.5,
            "points_per_minute": 0.04, "goal_involvement": 0.4,
            "defensive_contributions_rolling": 1.5,
            "fixture_difficulty": 3, "is_home": 0,
        },
    ]

    actuals = {1: 12, 2: 6}

    samples = trainer.generate_training_samples(pre_gw_stats, actuals)
    print(f"Training samples:\n{samples[['player_id', TARGET]].to_string()}\n")

    result = trainer.update_model(samples)
    print(f"Model updated: {result}")
