# AI-Enhanced Portfolio Optimization Platform

Optimize ETF portfolios with **Markowitz mean–variance optimization** and **Black‑Litterman views**, with an API + dashboard that exposes the **efficient frontier**, a simple **regime signal**, and **stress-test scenarios**.

**Roadmap / checklist**: `PROJECT-STATUS.md`

## Status
- **Backend**: FastAPI with `GET /health`, `POST /optimize`, `POST /efficient_frontier`, `GET /regime`, `POST /stress_test`
- **UI**: Next.js dashboard in `ui/` (runs optimization + frontier, includes Black‑Litterman toggle)

## Capabilities

Implemented:
- **Optimization**: Markowitz mean–variance portfolios (`max_sharpe`, `min_variance`) with constraints (long-only, optional shorts, optional max weight)
- **Efficient frontier**: frontier points + per-point weights/metrics (`POST /efficient_frontier`)
- **Black‑Litterman**: posterior mean from views + confidence (`black_litterman.enabled=true`)
- **Regime**: deterministic bull/bear signal + optional “bear-tilt” overlay (`GET /regime`, optional request toggle)
- **Stress tests**: stylized scenario shocks + drawdown/worst-case summaries (`POST /stress_test`)
- **Explainability**: deterministic `explanation` payload for UI rendering (no LLM)
- **UI**: Next.js dashboard in `ui/` (optimization + frontier + BL toggle)

Planned (see `PROJECT-STATUS.md`):
- **CVaR optimization** option (tail-risk objective)
- **Stronger regime awareness** (e.g., covariance per regime; ML classifier training)
- **Bring-your-own data**: upload a CSV of prices/returns to optimize custom universes (UI upload + API endpoint + validation)
- **Backtesting engine**, caching, and deployment polish

## Why this matters
Mean–variance optimization is powerful, but fragile: small changes in expected returns can swing weights dramatically. This project makes portfolio construction **explicit and inspectable**:
- **Show the tradeoff** (efficient frontier), not just a single point estimate
- **Incorporate views with confidence** (Black‑Litterman) instead of hand-editing returns in a spreadsheet
- **Make risk visible** (stress scenarios + regime context)

Principle: **Portfolio decisions should be explainable—not magical.**

## Product demo flow (3 steps)
- **User**: choose symbols + objective + constraints (optionally add Black‑Litterman views, enable regime tilt, run stress tests)
- **System**: loads local daily prices → computes returns → estimates \( \mu \) and \( \Sigma \) → (optional) applies BL posterior mean → solves CVXPY optimization → returns metrics + explanation
- **Output**: weights + expected return / volatility / Sharpe + a structured explanation payload + optional frontier/stress results

## UI snapshot
<img src="screenshot/ui-with-result.png" alt="Optimizer dashboard with results" width="960">

## Stack
- Python 3.10+
- FastAPI + Pydantic (API)
- NumPy/pandas (data)
- CVXPY (optimization scaffolding)
- PyTorch (regime model experiments)
- Redis (caching; optional)
- Next.js + TypeScript + Tailwind (UI in `ui/`)
  - Recharts, React Hook Form + Zod, TanStack Query, Radix UI

## Technical architecture
![Architecture overview](docs/architecture.svg)

## Repo Layout
- `service/`: FastAPI API surface (see `service/app.py`).
- `models/`: optimization + BL/regime/stress/explainability logic.
- `market_data/`: Stooq loader + return/covariance estimation (\( \mu \), \( \Sigma \)).
- `configs/`: YAML config examples (see `configs/baseline.yaml`).
- `data/`: local market data files (Stooq extract) + raw archives.
- `ui/`: Next.js front-end (see `ui/README.md`).

## Setup (local)

### Backend

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn service.app:app --reload
```

Notes:
- The API enables CORS for `http://localhost:3000` and `http://127.0.0.1:3000` by default (for the Next.js UI).
- Override via `CORS_ALLOW_ORIGINS` (comma-separated).
- If port `8000` is already in use, run: `uvicorn service.app:app --reload --port 8001`

### Frontend (Next.js)

```bash
cd ui
npm install
npm run dev
```

Then open `http://localhost:3000`.

Optional (API base URL + docs link base):

```bash
cp .env.example .env.local
```

## Try it (API)
- Interactive docs: `http://127.0.0.1:8000/docs`
- Health:

```bash
curl -sS "http://127.0.0.1:8000/health"
```

- Docker (API only):

```bash
# build
docker build -t portfolio-api:dev .

# run (maps host 8001 -> container 8000; mounts local data if needed)
docker run --rm -p 8001:8000 portfolio-api:dev

# health check
curl -sS "http://127.0.0.1:8001/health"
```

- Optimize (symbols must be available locally; see “Data & Config” below):

```bash
curl -sS -X POST "http://127.0.0.1:8000/optimize" \
  -H "Content-Type: application/json" \
  -d '{"symbols":["VTI","AGG","GLD","EFA","VNQ","BIL"],"target":"max_sharpe","allow_short":false,"risk_free_rate":0.02}'
```

Response includes:
- `allocations` + risk/return metrics
- `rationale`: short human summary
- `explanation`: structured payload (constraints, highlights, risk notes) for UI rendering

### Efficient frontier

```bash
curl -sS -X POST "http://127.0.0.1:8000/efficient_frontier" \
  -H "Content-Type: application/json" \
  -d '{"symbols":["VTI","AGG","GLD","EFA","VNQ","BIL"],"n_points":25,"allow_short":false,"risk_free_rate":0.02}'
```

### Black-Litterman (optional)

```bash
curl -sS -X POST "http://127.0.0.1:8000/optimize" \
  -H "Content-Type: application/json" \
  -d '{"symbols":["VTI","AGG","GLD","EFA","VNQ","BIL"],"target":"max_sharpe","allow_short":false,"risk_free_rate":0.02,"black_litterman":{"enabled":true,"tau":0.05,"views":[{"symbol":"GLD","excess_return":0.03,"confidence":0.8}]}}'
```

### Regime signal

```bash
curl -sS "http://127.0.0.1:8000/regime?benchmark_symbol=VTI&lookback_days=63&bull_threshold=0.02&bear_threshold=-0.02"
```

### Regime-aware tilt (optional)

```bash
curl -sS -X POST "http://127.0.0.1:8000/optimize" \
  -H "Content-Type: application/json" \
  -d '{"symbols":["VTI","AGG","GLD","EFA","VNQ","BIL"],"target":"max_sharpe","allow_short":false,"risk_free_rate":0.02,"regime":{"enabled":true,"model":"simple_threshold","benchmark_symbol":"VTI","lookback_days":63,"bull_threshold":0.02,"bear_threshold":-0.02,"bear_risky_mu_shift":-0.03}}'
```

### Stress test (defaults to equal-weight + built-in scenarios)

```bash
curl -sS -X POST "http://127.0.0.1:8000/stress_test" \
  -H "Content-Type: application/json" \
  -d '{"symbols":["VTI","AGG","GLD","EFA","VNQ","BIL"]}'
```

## Example output
![Efficient frontier example](outputs/frontier_manual_20260219_101317.png)

## Outputs
- Frontier plot script: `python scripts/generate_frontier_png.py`
  - Default output: `outputs/frontier_<label>_<YYYYMMDD_HHMMSS>.png`
  - Requires `matplotlib` (install on demand: `pip install matplotlib`)

## Data & Config
- **Data source**: local daily ETF prices from Stooq ASCII files in `data/data/daily/us/nyse/etfs/`
- **Universe (MVP)**: `VTI, IWM, EFA, VWO, VNQ, GLD, AGG, GOVT, TIP, LQD, HYG, BIL`
- **Symbol availability**: the API is currently limited to symbols that have local data files in the directory above (the UI lists the supported symbols). Requests for other symbols will return a “missing data” error.
- **CSV upload (planned)**: allow uploading a CSV of prices (wide format) or returns to run the same estimation + optimization pipeline without requiring Stooq files on disk.
- **Estimation**:
  - daily simple returns, aligned on the intersection of dates across symbols
  - annualized by 252 trading days (default)
  - minimum history window enforced (default 252 returns)
- **Config**: `configs/baseline.yaml` documents intended knobs; the API currently uses request fields (YAML wiring is tracked in `PROJECT-STATUS.md`).

## Development
- Format: `black .`
- Test: `pytest`

## Monitoring & Ops (recommended)
- Request logging, rate limits, and usage caps for any LLM rationale.
- Caching for heavy optimizations and scenario sweeps (Redis optional).
- Guardrails and disclosures for any generated explanations.

## Notes
This repository is for research and demonstration purposes and is not investment advice.
