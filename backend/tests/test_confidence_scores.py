"""Tests for player prediction confidence scores (0–1 range)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import pytest

from decision_engine import FPLDecisionEngine


def _row(**overrides) -> pd.Series:
    defaults = {
        "minutes": 80,
        "form": 5.0,
        "games_in_next_gw": 1,
        "fixture_difficulty": 3,
        "predicted_points": 5.0,
    }
    defaults.update(overrides)
    return pd.Series(defaults)


_calc = FPLDecisionEngine.calculate_prediction_confidence


def test_high_minutes_high_form_easy_fixture():
    score = _calc(None, _row(minutes=90, form=7.0, fixture_difficulty=2))
    assert 0.0 <= score <= 1.0


def test_low_minutes_rotation_risk():
    score = _calc(None, _row(minutes=20, form=2.0, games_in_next_gw=1))
    assert 0.0 <= score <= 1.0


def test_no_minutes_no_form():
    score = _calc(None, _row(minutes=0, form=0, games_in_next_gw=0))
    assert 0.0 <= score <= 1.0


def test_tough_fixture():
    score = _calc(None, _row(minutes=90, form=6.0, fixture_difficulty=5))
    assert 0.0 <= score <= 1.0


def test_dgw_easy_fixture():
    score = _calc(None, _row(minutes=85, form=8.0, games_in_next_gw=2, fixture_difficulty=2))
    assert 0.0 <= score <= 1.0


def test_best_case_is_highest():
    best = _calc(None, _row(minutes=90, form=8.0, games_in_next_gw=2, fixture_difficulty=2))
    worst = _calc(None, _row(minutes=10, form=1.0, games_in_next_gw=0, fixture_difficulty=5))
    assert best > worst


def test_starter_beats_rotation_risk():
    starter = _calc(None, _row(minutes=85, form=5.0))
    bench = _calc(None, _row(minutes=30, form=5.0))
    assert starter > bench


def test_good_form_beats_poor_form():
    good = _calc(None, _row(form=7.0))
    poor = _calc(None, _row(form=3.0))
    assert good >= poor


def test_easy_fixture_beats_hard():
    easy = _calc(None, _row(fixture_difficulty=2))
    hard = _calc(None, _row(fixture_difficulty=5))
    assert easy >= hard


@pytest.mark.parametrize("minutes,form,games,diff", [
    (0, 0, 0, 5),
    (90, 10, 2, 1),
    (45, 3.5, 1, 3),
    (60, 0, 0, 4),
    (90, 6, 1, 2),
    (10, 1, 0, 5),
])
def test_always_in_zero_one_range(minutes, form, games, diff):
    score = _calc(None, _row(
        minutes=minutes,
        form=form,
        games_in_next_gw=games,
        fixture_difficulty=diff,
    ))
    assert 0.0 <= score <= 1.0
