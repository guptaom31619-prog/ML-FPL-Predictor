import numpy as np

BUCKETS = [
    ("< 40",  None, 40),
    ("40-50",   40,  50),
    ("50-60",   50,  60),
    ("60-70",   60,  70),
    ("70-80",   70,  80),
    ("80-90",   80,  90),
    ("90-100",  90, 100),
    ("100+",   100, None),
]


class MonteCarloSimulator:
    def __init__(self, num_simulations: int = 1000, std_dev: float = 2.5) -> None:
        self.num_simulations = num_simulations
        self.std_dev = std_dev

    def simulate_player_points(self, mean_points: float) -> float:
        """Sample a single player's points from a normal distribution."""
        return float(max(0.0, np.random.normal(mean_points, self.std_dev)))

    def simulate_team(self, players: list[dict]) -> dict:
        """
        Run Monte Carlo simulations over a squad.

        Each player dict must contain a `predicted_points` field.
        Returns expected points, key statistics, and a probability distribution.
        """
        if not players:
            return {"error": "No players provided for simulation."}

        means = np.array([float(p.get("predicted_points", 0)) for p in players])
        n = len(means)

        # Shape: (num_simulations, num_players)
        samples = np.random.normal(
            loc=means,
            scale=self.std_dev,
            size=(self.num_simulations, n),
        )
        samples = np.clip(samples, 0, None)       # no negative points
        totals = samples.sum(axis=1)               # per-simulation team total

        avg    = float(np.mean(totals))
        median = float(np.median(totals))
        maximum = float(np.max(totals))
        minimum = float(np.min(totals))
        std    = float(np.std(totals))

        distribution = self._build_distribution(totals)

        top_performers = self._top_performers(players, samples)

        return {
            "expected_points": round(avg, 2),
            "median_points":   round(median, 2),
            "max_points":      round(maximum, 2),
            "min_points":      round(minimum, 2),
            "std_dev":         round(std, 2),
            "num_simulations": self.num_simulations,
            "distribution":    distribution,
            "top_performers":  top_performers,
        }

    def _build_distribution(self, totals: np.ndarray) -> dict:
        """Compute probability mass for each score bucket."""
        result = {}
        for label, low, high in BUCKETS:
            if low is None:
                mask = totals < high
            elif high is None:
                mask = totals >= low
            else:
                mask = (totals >= low) & (totals < high)
            result[label] = round(float(mask.sum()) / self.num_simulations, 4)
        return result

    def simulate_captain(self, player_prediction: dict) -> dict:
        """
        Simulate captain points (×2 multiplier) over N simulations.

        Returns expected points and probabilities for haul (≥10) and blank (≤2).
        """
        mean = float(player_prediction.get("predicted_points", 0))

        raw = np.random.normal(mean, self.std_dev, self.num_simulations)
        raw = np.clip(raw, 0, None)
        captain_pts = raw * 2

        avg = float(captain_pts.mean())
        prob_haul  = float((captain_pts >= 10).sum()) / self.num_simulations
        prob_blank = float((captain_pts <= 2).sum())  / self.num_simulations

        return {
            "name":             player_prediction.get("name", "Unknown"),
            "expected_points":  round(avg, 2),
            "probability_haul": round(prob_haul, 4),   # P(≥10 pts as captain)
            "probability_blank": round(prob_blank, 4),  # P(≤2 pts as captain)
        }

    def _top_performers(self, players: list[dict], samples: np.ndarray) -> list[dict]:
        """Return each player's simulated mean and std, sorted by mean descending."""
        rows = []
        for i, p in enumerate(players):
            col = samples[:, i]
            rows.append({
                "player_id":       p.get("player_id"),
                "name":            p.get("name"),
                "position":        p.get("position"),
                "predicted_points": round(float(p.get("predicted_points", 0)), 2),
                "simulated_mean":  round(float(col.mean()), 2),
                "simulated_std":   round(float(col.std()), 2),
            })
        return sorted(rows, key=lambda r: r["simulated_mean"], reverse=True)


if __name__ == "__main__":
    import json

    sample_players = [
        {"player_id": 1,  "name": "Raya",        "position": "GK",  "predicted_points": 6.0},
        {"player_id": 5,  "name": "Gabriel",      "position": "DEF", "predicted_points": 7.2},
        {"player_id": 6,  "name": "Saliba",       "position": "DEF", "predicted_points": 6.1},
        {"player_id": 36, "name": "Cash",         "position": "DEF", "predicted_points": 4.8},
        {"player_id": 37, "name": "Digne",        "position": "DEF", "predicted_points": 4.5},
        {"player_id": 16, "name": "Saka",         "position": "MID", "predicted_points": 8.5},
        {"player_id": 47, "name": "Rogers",       "position": "MID", "predicted_points": 7.5},
        {"player_id": 48, "name": "Tielemans",    "position": "MID", "predicted_points": 5.9},
        {"player_id": 81, "name": "Kluivert",     "position": "MID", "predicted_points": 6.9},
        {"player_id": 64, "name": "Watkins",      "position": "FWD", "predicted_points": 7.8},
        {"player_id": 97, "name": "Evanilson",    "position": "FWD", "predicted_points": 5.5},
    ]

    sim = MonteCarloSimulator(num_simulations=10_000)

    print("=== Team Simulation ===")
    result = sim.simulate_team(sample_players)
    summary = {k: v for k, v in result.items() if k != "top_performers"}
    print(json.dumps(summary, indent=2))

    print("\n=== Captain Simulation ===")
    captain_candidates = [
        {"name": "Saka",    "predicted_points": 8.5},
        {"name": "Watkins", "predicted_points": 7.8},
        {"name": "Gabriel", "predicted_points": 7.2},
    ]
    for candidate in captain_candidates:
        print(json.dumps(sim.simulate_captain(candidate), indent=2))
