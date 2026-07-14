# ML FPL Predictor

[![CI](https://github.com/guptaom31619-prog/ML-FPL-Predictor/actions/workflows/ci.yml/badge.svg)](https://github.com/guptaom31619-prog/ML-FPL-Predictor/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![React 19](https://img.shields.io/badge/React-19-61DAFB.svg)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688.svg)](https://fastapi.tiangolo.com/)

**Demo project** — full-stack ML app for Fantasy Premier League strategy.

Predict next-gameweek player points, analyse a 15-player squad, and get captain / transfer / chip recommendations with Monte Carlo risk profiles.

> Built as a portfolio / learning demo. Run locally — not packaged as a production SaaS deploy.

---

## What it does

| Capability | Detail |
|---|---|
| **Live FPL data** | Official FPL API — players, fixtures, injuries (refreshes every 10 min) |
| **Next-GW predictions** | Rolling-average features → LinearRegression / XGBoost / SGDRegressor |
| **Squad analyser** | Input squad + ITB + free transfers → full AI breakdown |
| **Decision engine** | Captain ranking, transfer simulation, chip timing, wildcard builder |
| **Monte Carlo** | 1,000-run team score distribution + captain haul/blank risk |
| **FPL UI** | Pitch drag-and-drop, FDR badges, deadline countdown, charts |
| **2025/26 rules** | Updated scoring (GK goals, defensive contributions, etc.) |

---

## Architecture

```
ML-FPL-Predictor/
├── backend/                    # FastAPI + ML pipeline
│   ├── api.py                  # REST endpoints
│   ├── decision_engine.py      # Strategy + wildcard builder
│   ├── live_data_service.py    # Live FPL API client
│   ├── data_pipeline.py        # Fetch + feature engineering
│   ├── train_model.py          # Full model training
│   ├── incremental_trainer.py  # Online SGD updates
│   ├── monte_carlo.py          # Point simulations
│   ├── scoring_engine.py       # Official FPL scoring rules
│   ├── validation.py           # Squad / formation rules
│   ├── requirements.txt
│   └── tests/                  # 176 CI-safe unit tests
├── frontend/                   # React 19 + Vite + Tailwind
│   └── src/
│       ├── pages/              # Home, TeamBuilder, Analysis
│       ├── components/         # Pitch, charts, FDR, transfers
│       └── api.js              # Axios client
├── .github/workflows/ci.yml    # Lint + test + build on every push
├── Makefile
├── LICENSE
└── README.md
```

**Flow:** Live FPL data → features → model predict → decision engine → Monte Carlo → React dashboard.

---

## Quick start

### Prerequisites

- Python **3.11+**
- Node.js **20+**
- macOS (XGBoost): `brew install libomp`

### Install

```bash
git clone https://github.com/guptaom31619-prog/ML-FPL-Predictor.git
cd ML-FPL-Predictor
make setup
```

### Configure

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

### Train model

```bash
make pipeline
```

Fetches live FPL data and trains the prediction model (~2 min).

### Run

```bash
make dev
```

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://127.0.0.1:8000 |
| Swagger docs | http://127.0.0.1:8000/docs |

---

## Makefile

| Command | Description |
|---------|-------------|
| `make setup` | Install Python + Node dependencies |
| `make pipeline` | Fetch FPL data + train model |
| `make dev` | Start backend + frontend |
| `make backend` | FastAPI only (`:8000`) |
| `make frontend` | Vite only (`:5173`) |
| `make test` | CI-safe unit tests (176) |
| `make test-all` | All tests (needs `model.pkl` + network) |
| `make lint` | Ruff lint |
| `make build-frontend` | Production Vite build |
| `make clean` | Remove generated model / datasets / dist |

---

## API

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/status` | Current GW, deadline, fixtures |
| `GET` | `/players` | Live player stats + injuries |
| `POST` | `/analyze-squad` | Full AI analysis for a 15-player squad |
| `POST` | `/optimize-team` | Captains, transfers, chips, Monte Carlo |

### Example — `POST /analyze-squad`

```json
{
  "squad": [328, 355, 370, 352, 303, 311, 285, 427, 17, 100, 150, 200, 250, 400, 450],
  "itb": 2.0,
  "free_transfers": 2,
  "chips_available": ["wildcard", "bench_boost", "triple_captain"]
}
```

Returns starting XI, bench order, captain / vice, transfer suggestion, chip recommendation, Monte Carlo distribution, and (when relevant) a full wildcard / free-hit squad.

---

## Tech stack

| Layer | Tech |
|-------|------|
| ML | scikit-learn, XGBoost, SGDRegressor (incremental) |
| Backend | FastAPI, uvicorn, pandas, numpy, joblib |
| Data | Official FPL API |
| Frontend | React 19, Vite, Tailwind CSS v4, Recharts, Axios |
| Drag & drop | `@hello-pangea/dnd` |
| CI | GitHub Actions — ruff, pytest, ESLint, Vite build |
| Tests | pytest — 176 unit tests |

---

## CI

On every push / PR to `main`:

1. **Backend** — ruff lint + unit tests  
2. **Frontend** — ESLint + production build  
3. **Structure** — critical files present  

---

## Notes

- `model.pkl`, `*.csv` datasets, and `.env` files are gitignored — generate them with `make pipeline`
- No API keys required — uses the public FPL API only
- Integration tests that need a trained model / live network are excluded from CI (`make test-all` locally)

---

## License

MIT © Om Gupta
