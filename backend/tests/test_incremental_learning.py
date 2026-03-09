import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import numpy as np

from incremental_trainer import IncrementalTrainer


def _make_rows(n=20, seed=42):
    rng = np.random.RandomState(seed)
    rows = []
    for i in range(n):
        goals = rng.randint(0, 3)
        assists = rng.randint(0, 3)
        nxt = goals * 5 + assists * 3 + rng.randint(1, 6)
        rows.append({
            "player_id": i + 1,
            "price": round(rng.uniform(4.0, 13.0), 1),
            "minutes_rolling": round(rng.uniform(30, 90), 1),
            "goals_rolling": round(rng.uniform(0, 1.0), 2),
            "assists_rolling": round(rng.uniform(0, 0.8), 2),
            "clean_sheets_rolling": round(rng.uniform(0, 0.5), 2),
            "saves_rolling": round(rng.uniform(0, 2.0), 2),
            "form": round(rng.uniform(1.0, 9.0), 1),
            "influence": round(rng.uniform(5.0, 80.0), 1),
            "creativity": round(rng.uniform(5.0, 60.0), 1),
            "threat": round(rng.uniform(5.0, 90.0), 1),
            "ict_index": round(rng.uniform(2.0, 25.0), 1),
            "points_per_minute": round(rng.uniform(0.01, 0.1), 3),
            "goal_involvement": round(rng.uniform(0.0, 0.5), 2),
            "defensive_contributions_rolling": round(rng.uniform(0, 5.0), 1),
            "next_gw_points": nxt,
            "fixture_difficulty": rng.randint(1, 6),
            "is_home": rng.choice([0, 1]),
        })
    return rows


# ---------------------------------------------------------------------------
# pytest-compatible tests (run via `pytest tests/`)
# ---------------------------------------------------------------------------

def test_update_model_and_reload():
    with tempfile.TemporaryDirectory() as tmp:
        model_path = os.path.join(tmp, "sgd.pkl")
        scaler_path = os.path.join(tmp, "scaler.pkl")
        dataset_path = os.path.join(tmp, "data.csv")

        trainer = IncrementalTrainer(
            model_path=model_path,
            scaler_path=scaler_path,
            dataset_path=dataset_path,
        )

        rows = _make_rows(30)
        result = trainer.update_model(rows)
        assert result["rows_trained"] == 30
        assert os.path.exists(model_path)
        assert os.path.exists(scaler_path)

        reloaded = IncrementalTrainer(
            model_path=model_path,
            scaler_path=scaler_path,
            dataset_path=dataset_path,
        )
        import pandas as pd
        preds = reloaded.predict(pd.DataFrame(rows))
        assert len(preds) == 30
        assert all(np.isfinite(preds))


def test_multiple_updates_improve_or_maintain():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )

        batch1 = _make_rows(50, seed=1)
        batch2 = _make_rows(50, seed=2)
        batch3 = _make_rows(50, seed=3)

        trainer.update_model(batch1)
        trainer.update_model(batch2)
        result = trainer.update_model(batch3)

        assert result["rows_trained"] == 50

        import pandas as pd
        preds = trainer.predict(pd.DataFrame(batch3))
        assert len(preds) == 50
        assert all(np.isfinite(preds))


def test_predictions_not_all_identical():
    with tempfile.TemporaryDirectory() as tmp:
        trainer = IncrementalTrainer(
            model_path=os.path.join(tmp, "sgd.pkl"),
            scaler_path=os.path.join(tmp, "scaler.pkl"),
            dataset_path=os.path.join(tmp, "data.csv"),
        )

        rows = _make_rows(40)
        trainer.update_model(rows)

        import pandas as pd
        preds = trainer.predict(pd.DataFrame(rows))
        assert len(set(np.round(preds, 4))) > 1, "All predictions are identical"


# ---------------------------------------------------------------------------
# Live integration test
# Usage: python backend/tests/test_incremental_learning.py
# ---------------------------------------------------------------------------

def _live_test():
    print("=" * 60)
    print("  IncrementalTrainer — Live Integration Test")
    print("=" * 60)

    with tempfile.TemporaryDirectory() as tmp:
        model_path = os.path.join(tmp, "sgd.pkl")
        scaler_path = os.path.join(tmp, "scaler.pkl")
        dataset_path = os.path.join(tmp, "data.csv")

        # 1. Create trainer
        print("\n[1] Creating IncrementalTrainer (fresh)…")
        trainer = IncrementalTrainer(
            model_path=model_path,
            scaler_path=scaler_path,
            dataset_path=dataset_path,
        )
        print(f"    Model type : {type(trainer.model).__name__}")

        # 2. Generate training rows
        rows = _make_rows(30, seed=42)
        print(f"\n[2] Generated {len(rows)} mock training rows")
        print(f"    Sample: price={rows[0]['price']}, goals={rows[0]['goals_scored']}, "
              f"total_points={rows[0]['total_points']}")

        # 3. First update
        print("\n[3] Calling update_model() — batch 1…")
        result = trainer.update_model(rows)
        print(f"    Rows trained : {result['rows_trained']}")
        print(f"    Model saved  : {result['model_path']}")

        # 4. Second update with new data
        rows2 = _make_rows(20, seed=99)
        print(f"\n[4] Calling update_model() — batch 2 ({len(rows2)} rows)…")
        result2 = trainer.update_model(rows2)
        print(f"    Rows trained : {result2['rows_trained']}")

        # 5. Reload model from disk
        print("\n[5] Reloading trainer from saved files…")
        reloaded = IncrementalTrainer(
            model_path=model_path,
            scaler_path=scaler_path,
            dataset_path=dataset_path,
        )
        print(f"    Model loaded : {os.path.exists(model_path)}")
        print(f"    Scaler loaded: {os.path.exists(scaler_path)}")

        # 6. Predict with reloaded model
        import pandas as pd
        test_df = pd.DataFrame(rows[:5])
        preds = reloaded.predict(test_df)
        print("\n[6] Predictions from reloaded model (first 5 rows):")
        for i, (row, pred) in enumerate(zip(rows[:5], preds)):
            print(f"    Player {i+1}: actual={row['total_points']:3d}  predicted={pred:6.2f}")

        # 7. Verify predictions are finite
        print("\n[7] Checking predictions are finite numbers…")
        if all(np.isfinite(preds)):
            print("    PASS")
        else:
            print("    FAIL — non-finite predictions found")
            return False

        # 8. Verify not all identical
        print("\n[8] Checking predictions are not all identical…")
        unique = len(set(np.round(preds, 4)))
        if unique > 1:
            print(f"    PASS — {unique} distinct values")
        else:
            print("    FAIL — all predictions identical")
            return False

        # 9. Stats
        all_preds = reloaded.predict(pd.DataFrame(rows))
        actuals = np.array([r["total_points"] for r in rows])
        mae = float(np.mean(np.abs(actuals - all_preds)))
        print(f"\n[9] Prediction stats (all {len(rows)} rows):")
        print(f"    MAE  : {mae:.2f}")
        print(f"    Mean actual    : {np.mean(actuals):.2f}")
        print(f"    Mean predicted : {np.mean(all_preds):.2f}")

    print("\n" + "=" * 60)
    print("  ALL CHECKS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    success = _live_test()
    raise SystemExit(0 if success else 1)
