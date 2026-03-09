# ============================================================================
# FPL AI Predictor — Makefile
# ============================================================================
# Usage:
#   make           → show available targets
#   make setup     → install all dependencies
#   make pipeline  → fetch latest FPL data and retrain model
#   make dev       → start backend + frontend together
#   make test      → run all unit tests (CI-safe)
#   make test-all  → run ALL tests (needs model.pkl + network)
#   make lint      → lint Python code with ruff
#   make help      → list all targets
# ============================================================================

PYTHON      := python3
PIP         := $(PYTHON) -m pip
BACKEND_DIR := backend
FRONTEND_DIR := frontend
PORT        := 8000

.DEFAULT_GOAL := help

# Integration tests that require model.pkl + live FPL API
INTEGRATION_TESTS := \
	--ignore=tests/test_model_prediction.py \
	--ignore=tests/test_full_system.py \
	--ignore=tests/test_decision_engine.py \
	--ignore=tests/test_api.py

# ── Colours ──────────────────────────────────────────────────────────────────
BOLD  := \033[1m
GREEN := \033[0;32m
CYAN  := \033[0;36m
RESET := \033[0m

# ── Help ─────────────────────────────────────────────────────────────────────

.PHONY: help
help:
	@echo ""
	@echo "$(BOLD)FPL AI Predictor$(RESET)"
	@echo ""
	@echo "  $(CYAN)make setup$(RESET)          Install all dependencies"
	@echo "  $(CYAN)make pipeline$(RESET)       Fetch data → retrain model"
	@echo "  $(CYAN)make backend$(RESET)        Start FastAPI server  (port $(PORT))"
	@echo "  $(CYAN)make frontend$(RESET)       Start Vite dev server (port 5173)"
	@echo "  $(CYAN)make dev$(RESET)            Start backend + frontend together"
	@echo "  $(CYAN)make train$(RESET)          Retrain model from existing dataset"
	@echo "  $(CYAN)make data$(RESET)           Fetch latest FPL data only"
	@echo "  $(CYAN)make test$(RESET)           Run unit tests (CI-safe, no model needed)"
	@echo "  $(CYAN)make test-all$(RESET)       Run ALL tests (needs model.pkl + network)"
	@echo "  $(CYAN)make lint$(RESET)           Lint Python code with ruff"
	@echo "  $(CYAN)make build-frontend$(RESET) Production build of frontend"
	@echo "  $(CYAN)make install-py$(RESET)     Install Python dependencies"
	@echo "  $(CYAN)make install-js$(RESET)     Install Node dependencies"
	@echo "  $(CYAN)make kill-backend$(RESET)   Kill any process on port $(PORT)"
	@echo "  $(CYAN)make clean$(RESET)          Remove generated files (model, dataset)"
	@echo ""

# ── Install ──────────────────────────────────────────────────────────────────

.PHONY: setup
setup: install-py install-js
	@echo "$(GREEN)✓ All dependencies installed$(RESET)"

.PHONY: install-py
install-py:
	@echo "$(BOLD)Installing Python dependencies…$(RESET)"
	$(PIP) install -r $(BACKEND_DIR)/requirements.txt

.PHONY: install-js
install-js:
	@echo "$(BOLD)Installing Node dependencies…$(RESET)"
	cd $(FRONTEND_DIR) && npm install

# ── Data & Training ──────────────────────────────────────────────────────────

.PHONY: data
data:
	@echo "$(BOLD)Fetching latest FPL player + fixture data…$(RESET)"
	cd $(BACKEND_DIR) && $(PYTHON) data_pipeline.py

.PHONY: train
train:
	@echo "$(BOLD)Retraining model…$(RESET)"
	cd $(BACKEND_DIR) && $(PYTHON) train_model.py

.PHONY: pipeline
pipeline: data train
	@echo "$(GREEN)✓ Data pipeline + training complete$(RESET)"

# ── Testing & Linting ────────────────────────────────────────────────────────

.PHONY: test
test:
	@echo "$(BOLD)Running unit tests (CI-safe)…$(RESET)"
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest tests/ -v --tb=short $(INTEGRATION_TESTS)

.PHONY: test-all
test-all:
	@echo "$(BOLD)Running ALL tests (integration + unit)…$(RESET)"
	cd $(BACKEND_DIR) && $(PYTHON) -m pytest tests/ -v --tb=short

.PHONY: lint
lint:
	@echo "$(BOLD)Linting Python code…$(RESET)"
	cd $(BACKEND_DIR) && $(PYTHON) -m ruff check . --select E,F,W,I --ignore E501

# ── Build ────────────────────────────────────────────────────────────────────

.PHONY: build-frontend
build-frontend:
	@echo "$(BOLD)Building frontend for production…$(RESET)"
	cd $(FRONTEND_DIR) && npm run build
	@echo "$(GREEN)✓ Frontend built → $(FRONTEND_DIR)/dist/$(RESET)"

# ── Servers ──────────────────────────────────────────────────────────────────

.PHONY: kill-backend
kill-backend:
	@lsof -ti :$(PORT) | xargs kill -9 2>/dev/null || true

.PHONY: backend
backend: kill-backend
	@echo "$(BOLD)Starting FastAPI backend on http://127.0.0.1:$(PORT)$(RESET)"
	@echo "  Docs: http://127.0.0.1:$(PORT)/docs"
	cd $(BACKEND_DIR) && uvicorn api:app --reload --port $(PORT)

.PHONY: frontend
frontend:
	@echo "$(BOLD)Starting Vite frontend on http://localhost:5173$(RESET)"
	cd $(FRONTEND_DIR) && npm run dev

.PHONY: dev
dev: kill-backend
	@echo "$(BOLD)Starting backend + frontend…$(RESET)"
	@trap 'kill 0' INT; \
	cd $(BACKEND_DIR) && uvicorn api:app --reload --port $(PORT) & \
	cd $(FRONTEND_DIR) && npm run dev & \
	wait

# ── All-in-one ───────────────────────────────────────────────────────────────

.PHONY: all
all: setup pipeline dev

# ── Clean ────────────────────────────────────────────────────────────────────

.PHONY: clean
clean:
	@echo "$(BOLD)Removing generated artefacts…$(RESET)"
	rm -f $(BACKEND_DIR)/model.pkl
	rm -f $(BACKEND_DIR)/sgd_model.pkl
	rm -f $(BACKEND_DIR)/sgd_scaler.pkl
	rm -f $(BACKEND_DIR)/players_dataset.csv
	rm -rf $(FRONTEND_DIR)/dist
	@echo "$(GREEN)✓ Clean$(RESET)"
