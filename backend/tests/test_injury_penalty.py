"""Tests for injury / availability penalties on adjusted predictions."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd
import pytest

from decision_engine import FPLDecisionEngine

_adjust = FPLDecisionEngine.adjust_prediction


def _row(**overrides) -> pd.Series:
    defaults = {
        "predicted_points": 8.0,
        "games_in_next_gw": 1,
        "fixture_difficulty": 3,
        "status": "a",
        "chance_of_playing_next_round": 100,
    }
    defaults.update(overrides)
    return pd.Series(defaults)


def test_available_player_no_penalty():
    base = _adjust(None, _row())
    assert base == 8.0


def test_injured_player_halved():
    result = _adjust(None, _row(status="i"))
    assert result == pytest.approx(8.0 * 0.5, abs=0.01)


def test_suspended_player_halved():
    result = _adjust(None, _row(status="s"))
    assert result == pytest.approx(8.0 * 0.5, abs=0.01)


def test_doubtful_player_halved():
    result = _adjust(None, _row(status="d"))
    assert result == pytest.approx(8.0 * 0.5, abs=0.01)


def test_injured_always_less_than_available():
    available = _adjust(None, _row(status="a"))
    injured = _adjust(None, _row(status="i"))
    assert injured < available


def test_low_chance_of_playing_stacks_with_injury():
    result = _adjust(None, _row(status="i", chance_of_playing_next_round=25))
    expected = 8.0 * 0.5 * 0.7
    assert result == pytest.approx(expected, abs=0.01)


def test_low_chance_of_playing_alone():
    result = _adjust(None, _row(status="a", chance_of_playing_next_round=50))
    expected = 8.0 * 0.7
    assert result == pytest.approx(expected, abs=0.01)


def test_75_percent_chance_no_extra_penalty():
    result = _adjust(None, _row(status="a", chance_of_playing_next_round=75))
    assert result == 8.0


def test_none_chance_treated_as_full():
    result = _adjust(None, _row(status="a", chance_of_playing_next_round=None))
    assert result == 8.0
