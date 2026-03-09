import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pandas as pd

from incremental_trainer import TARGET, IncrementalTrainer


def _sample_rows():
    base = {
        "minutes_rolling": 70.0, "goals_rolling": 0.2, "assists_rolling": 0.1,
        "clean_sheets_rolling": 0.1, "saves_rolling": 0.0,
        "points_per_minute": 0.05, "goal_involvement": 0.3,
        "defensive_contributions_rolling": 1.0,
    }
    return [
        {
            **base, "player_id": 1, "price": 12.5,
            "form": 7.2, "influence": 60.0, "creativity": 40.0,
            "threat": 80.0, "ict_index": 18.5, "next_gw_points": 12,
            "fixture_difficulty": 2, "is_home": 1,
        },
        {
            **base, "player_id": 2, "price": 6.0,
            "form": 4.8, "influence": 30.0, "creativity": 25.0,
            "threat": 20.0, "ict_index": 7.5, "next_gw_points": 6,
            "fixture_difficulty": 3, "is_home": 0,
        },
        {
            **base, "player_id": 3, "price": 5.5,
            "form": 2.0, "influence": 10.0, "creativity": 8.0,
            "threat": 5.0, "ict_index": 2.5, "next_gw_points": 2,
            "fixture_difficulty": 4, "is_home": 0,
        },
    ]


def test_update_model_returns_correct_keys():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )
        result = trainer.update_model(_sample_rows())
        assert "rows_trained" in result
        assert "model_path" in result
        assert result["rows_trained"] == 3


def test_update_model_persists_files():
    with tempfile.TemporaryDirectory() as tmp:
        model_path  = os.path.join(tmp, "sgd.pkl")
        scaler_path = os.path.join(tmp, "scaler.pkl")
        trainer = IncrementalTrainer(
            model_path=model_path,
            scaler_path=scaler_path,
            dataset_path=os.path.join(tmp, "data.csv"),
        )
        trainer.update_model(_sample_rows())
        assert os.path.exists(model_path)
        assert os.path.exists(scaler_path)


def test_append_new_data_creates_csv():
    with tempfile.TemporaryDirectory() as tmp:
        csv_path = os.path.join(tmp, "data.csv")
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=csv_path,
        )
        trainer.append_new_data(_sample_rows())
        assert os.path.exists(csv_path)
        df = pd.read_csv(csv_path)
        assert len(df) == 3


def test_generate_training_samples_filters_missing_actuals():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )
        rows = _sample_rows()
        # Only provide actuals for 2 of 3 players
        actuals = {1: 12, 2: 6}
        samples = trainer.generate_training_samples(rows, actuals)
        assert len(samples) == 2
        assert set(samples["player_id"]) == {1, 2}


def test_generate_training_samples_correct_target():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )
        actuals = {1: 15, 2: 3, 3: 7}
        samples = trainer.generate_training_samples(_sample_rows(), actuals)
        pts = dict(zip(samples["player_id"], samples[TARGET]))
        assert pts[1] == 15
        assert pts[2] == 3
        assert pts[3] == 7


def test_predict_returns_array():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )
        trainer.update_model(_sample_rows())
        df = pd.DataFrame(_sample_rows())
        preds = trainer.predict(df)
        assert len(preds) == 3
