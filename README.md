# FPL AI Predictor

A full-stack machine learning application that predicts Fantasy Premier League player performance, analyses your squad, and provides live gameweek strategy recommendations — captain picks, transfer advice, chip timing, and optimal starting XI.

---

## Features

- **Live FPL data** — real-time player stats, fixtures, injuries, and availability from the official FPL API (auto-refreshes every 10 min)
- **Next-GW predictions** — model trained on per-gameweek rolling averages to predict each player's upcoming gameweek points
- **Squad analyser** — input your 15-player squad, ITB, and free transfers; get a full AI breakdown for the next gameweek
- **Decision engine** — fixture-adjusted predictions, rotation penalties, captain + vice-captain ranking, transfer simulation, chip recommendations
- **Wildcard / Free Hit builder** — when a chip is recommended, the AI builds the best possible 15-player squad from scratch within your budget
- **Monte Carlo simulation** — 1,000-run team score distribution and captain haul/blank risk profiling
- **FPL-style UI** — interactive pitch with drag-and-drop, injury flags, FDR badges, deadline countdown, fixture difficulty strip
- **2025/26 scoring rules** — implements the latest FPL scoring (GK goals = 10 pts, goals conceded penalties, defensive contributions)
- **Incremental learning** — SGDRegressor updates after each gameweek without full retraining
- **CI/CD** — GitHub Actions for linting, testing, and building on every push

---

## Project Structure

```
.
├── Makefile                    # All common commands
├── .gitignore
├── .github/workflows/
│   ├── ci.yml                  # Lint + test on every push/PR
│   └── cd.yml                  # Build + validate on main/master
│
├── backend/
│   ├── api.py                  # FastAPI endpoints
│   ├── decision_engine.py      # FPL strategy engine + wildcard builder
│   ├── live_data_service.py    # Live FPL API client with background refresh
│   ├── validation.py           # Squad validation rules
│   ├── scoring_engine.py       # Official FPL 2025/26 scoring rules
│   ├── monte_carlo.py          # Monte Carlo point simulations
│   ├── incremental_trainer.py  # Online learning (SGDRegressor)
│   ├── data_pipeline.py        # Data fetch + feature engineering
│   ├── train_model.py          # Full model training pipeline
│   ├── requirements.txt
│   ├── .env.example
│   └── tests/                  # 176 unit tests (16 test files)
│
└── frontend/
    ├── index.html
    ├── vite.config.js
    ├── package.json
    ├── .env.example
    └── src/
        ├── api.js              # Axios API client
        ├── App.jsx             # Router / navigation
        ├── main.jsx
        ├── index.css           # Tailwind base
        ├── pages/
        │   ├── Home.jsx        # Landing page
        │   ├── TeamBuilder.jsx # Squad input + player list
        │   └── Analysis.jsx    # Full AI analysis dashboard
        └── components/
            ├── Pitch.jsx           # Interactive football pitch
            ├── PredictionChart.jsx  # Predicted points bar chart
            ├── CaptainChart.jsx     # Captain ranking chart
            ├── ConfidenceBars.jsx   # Prediction confidence
            ├── FixtureDifficulty.jsx# FDR badges + difficulty bars
            ├── MonteCarloChart.jsx  # Score distribution chart
            └── TransferImpact.jsx   # Transfer suggestion display
```

---

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- macOS: `brew install libomp` (XGBoost dependency)

### 1. Clone and install

```bash
git clone https://github.com/your-username/fpl-ai-predictor.git
cd fpl-ai-predictor
make setup
```

### 2. Configure environment

```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env.local
```

### 3. Fetch data and train model

```bash
make pipeline
```

This fetches live FPL data and trains the prediction model. Takes ~2 minutes.

### 4. Start the application

```bash
make dev
```

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://127.0.0.1:8000 |
| API docs (Swagger) | http://127.0.0.1:8000/docs |

---

## Makefile Commands

| Command | Description |
|---------|-------------|
| `make setup` | Install all Python + Node dependencies |
| `make pipeline` | Fetch FPL data + train model |
| `make dev` | Start backend + frontend together |
| `make backend` | Start FastAPI server only |
| `make frontend` | Start Vite dev server only |
| `make test` | Run 176 unit tests (CI-safe, no model needed) |
| `make test-all` | Run ALL tests including integration tests |
| `make lint` | Lint Python code with ruff |
| `make build-frontend` | Production frontend build |
| `make clean` | Remove generated model, datasets, and dist |
| `make all` | Full cold start: setup + pipeline + dev |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |
| `GET` | `/status` | Current GW, deadline, fixtures, teams |
| `GET` | `/players` | All players with live stats, injuries, news |
| `POST` | `/analyze-squad` | Full AI analysis for a 15-player squad |
| `POST` | `/optimize-team` | Strategy report (captains, transfers, chips, Monte Carlo) |

### POST /analyze-squad

```json
{
  "squad": [328, 355, 370, 352, 303, 311, 285, 427, 17, 100, 150, 200, 250, 400, 450],
  "itb": 2.0,
  "free_transfers": 2,
  "chips_available": ["wildcard", "bench_boost", "triple_captain"]
}
```

Returns: optimal starting XI, bench order, captain + vice-captain, transfer suggestion, chip recommendation, Monte Carlo distribution, fixture difficulty, and (if wildcard/free-hit is recommended) a full replacement squad.

---

## CI/CD

GitHub Actions workflows run automatically:

- **CI** (`ci.yml`) — every push/PR: ruff lint + 176 pytest unit tests + frontend build
- **CD** (`cd.yml`) — on `main`/`master`: full build + test + frontend artifact upload

---

## Deployment

### Environment Variables

| Variable | Where | Description |
|----------|-------|-------------|
| `VITE_API_BASE_URL` | Frontend `.env.local` | Backend API URL |
| `PORT` | Backend `.env` | FastAPI server port (default: 8000) |
| `CORS_ORIGINS` | Backend `.env` | Allowed frontend origins (comma-separated) |

### Vercel (frontend)

1. Connect GitHub repo to Vercel
2. Set root directory to `frontend`
3. Set `VITE_API_BASE_URL` in Vercel → Settings → Environment Variables
4. Framework preset: **Vite** — build command `npm run build`, output dir `dist`

### GCP Cloud Run (backend)

```bash
# Train model locally first
make pipeline

# Deploy
gcloud run deploy fpl-api \
  --source backend/ \
  --region europe-west2 \
  --allow-unauthenticated \
  --set-env-vars CORS_ORIGINS=https://your-app.vercel.app
```

> `model.pkl` and CSV datasets are excluded from git. Run `make pipeline` locally and include generated files in your Docker image or mount via Cloud Storage.

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| ML | scikit-learn (LinearRegression, SGDRegressor), XGBoost |
| Backend | FastAPI, uvicorn, pandas, numpy, joblib |
| Live data | FPL official API (bootstrap-static, fixtures, element-summary) |
| Frontend | React 19, Vite, Tailwind CSS v4, Recharts, Axios |
| Drag & drop | @hello-pangea/dnd |
| CI/CD | GitHub Actions |
| Testing | pytest (176 tests), unittest.mock |

---

## Security

- `.env` files are in `.gitignore` — never committed to version control
- `model.pkl`, `sgd_model.pkl`, all `.csv` datasets are gitignored
- No hardcoded API keys, secrets, or credentials anywhere in source code
- Frontend only exposes `VITE_`-prefixed env vars to the browser (Vite built-in protection)
- The only external API used is the public FPL API (no authentication required)

---

## License

MIT
