import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Any, Dict, List

from models.black_litterman import BlackLittermanView as BlackLittermanViewDC
from models.regime import compute_regime_simple_threshold
from models.optimize import efficient_frontier, optimize_portfolio
from models.stress_test import StressScenario as StressScenarioDC, run_stress_test

app = FastAPI(title="AI-Enhanced Portfolio Optimization Platform")

# Allow the Next.js UI to call the API in local development.
cors_origins_env = os.getenv(
    "CORS_ALLOW_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
)
cors_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BlackLittermanViewIn(BaseModel):
    symbol: str
    expected_return: float | None = None
    excess_return: float | None = None
    confidence: float = 0.6


class BlackLittermanRequest(BaseModel):
    enabled: bool = False
    tau: float = 0.05
    views: List[BlackLittermanViewIn] = []


class RegimeRequest(BaseModel):
    enabled: bool = False
    model: str = "simple_threshold"
    benchmark_symbol: str = "VTI"
    lookback_days: int = 63
    bull_threshold: float = 0.02
    bear_threshold: float = -0.02
    bear_risky_mu_shift: float = -0.03


class RegimeResponse(BaseModel):
    regime: str
    probability: float
    probability_bull: float
    signal_return: float
    lookback_days: int
    benchmark_symbol: str
    bull_threshold: float
    bear_threshold: float
    status: str = "ok"


class OptimizationRequest(BaseModel):
    symbols: List[str]
    target: str = "max_sharpe"
    allow_short: bool = False
    risk_free_rate: float = 0.02
    max_weight: float | None = None
    black_litterman: BlackLittermanRequest | None = None
    regime: RegimeRequest | None = None


class Allocation(BaseModel):
    symbol: str
    weight: float


class OptimizationResponse(BaseModel):
    allocations: List[Allocation]
    expected_return: float
    volatility: float
    sharpe_ratio: float
    regime: RegimeResponse | None = None
    explanation: Dict[str, Any] | None = None
    rationale: str
    status: str = "ok"


class EfficientFrontierRequest(BaseModel):
    symbols: List[str]
    n_points: int = 25
    allow_short: bool = False
    risk_free_rate: float = 0.02
    max_weight: float | None = None
    black_litterman: BlackLittermanRequest | None = None
    regime: RegimeRequest | None = None


class EfficientFrontierPoint(BaseModel):
    allocations: List[Allocation]
    expected_return: float
    volatility: float
    sharpe_ratio: float


class AssetMetric(BaseModel):
    symbol: str
    expected_return: float
    volatility: float


class EfficientFrontierResponse(BaseModel):
    points: List[EfficientFrontierPoint]
    asset_metrics: List[AssetMetric] | None = None
    regime: RegimeResponse | None = None
    status: str = "ok"


class StressScenarioIn(BaseModel):
    name: str
    shock_bps: float | None = None
    shocks: Dict[str, float] | None = None


class StressTestRequest(BaseModel):
    symbols: List[str]
    weights: Dict[str, float] | None = None
    scenarios: List[StressScenarioIn] | None = None


class StressScenarioOut(BaseModel):
    name: str
    portfolio_return: float
    portfolio_drawdown: float
    recovery_years_estimate: float | None = None
    asset_shocks: Dict[str, float]


class StressTestResponse(BaseModel):
    symbols: List[str]
    weights: Dict[str, float]
    portfolio_expected_return: float
    worst_case_loss: float
    scenarios: List[StressScenarioOut]
    status: str = "ok"


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/regime", response_model=RegimeResponse)
def regime(
    benchmark_symbol: str = "VTI",
    lookback_days: int = 63,
    bull_threshold: float = 0.02,
    bear_threshold: float = -0.02,
) -> RegimeResponse:
    try:
        r = compute_regime_simple_threshold(
            benchmark_symbol=benchmark_symbol,
            lookback_days=lookback_days,
            bull_threshold=bull_threshold,
            bear_threshold=bear_threshold,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    return RegimeResponse(
        regime=r.regime,
        probability=r.probability,
        probability_bull=r.probability_bull,
        signal_return=r.signal_return,
        lookback_days=r.lookback_days,
        benchmark_symbol=r.benchmark_symbol,
        bull_threshold=r.bull_threshold,
        bear_threshold=r.bear_threshold,
    )


@app.post("/optimize", response_model=OptimizationResponse)
def optimize(req: OptimizationRequest) -> OptimizationResponse:
    try:
        bl_enabled = bool(req.black_litterman and req.black_litterman.enabled)
        bl_tau = float(req.black_litterman.tau) if req.black_litterman else 0.05
        bl_views = (
            [
                BlackLittermanViewDC(
                    symbol=v.symbol,
                    expected_return=v.expected_return,
                    excess_return=v.excess_return,
                    confidence=v.confidence,
                )
                for v in (req.black_litterman.views if req.black_litterman else [])
            ]
            if bl_enabled
            else []
        )

        regime_enabled = bool(req.regime and req.regime.enabled)
        if req.regime and req.regime.model != "simple_threshold":
            raise ValueError("Only regime.model='simple_threshold' is supported in the MVP")

        out = optimize_portfolio(
            req.symbols,
            target=req.target,  # validated inside optimizer
            allow_short=req.allow_short,
            risk_free_rate=req.risk_free_rate,
            max_weight=req.max_weight,
            use_black_litterman=bl_enabled,
            black_litterman_tau=bl_tau,
            black_litterman_views=bl_views if bl_views else None,
            use_regime=regime_enabled,
            regime_benchmark_symbol=(req.regime.benchmark_symbol if req.regime else "VTI"),
            regime_lookback_days=(req.regime.lookback_days if req.regime else 63),
            regime_bull_threshold=(req.regime.bull_threshold if req.regime else 0.02),
            regime_bear_threshold=(req.regime.bear_threshold if req.regime else -0.02),
            regime_bear_risky_mu_shift=(req.regime.bear_risky_mu_shift if req.regime else -0.03),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    allocations = [
        Allocation(symbol=s, weight=float(out["weights"][s.strip().upper()]))
        for s in req.symbols
    ]
    explanation = out.get("explanation")
    if isinstance(explanation, dict) and explanation.get("summary"):
        rationale = str(explanation["summary"])
    else:
        rationale = "Mean-variance optimization (Markowitz) on historical daily returns; estimates annualized (252 trading days)."
        if req.black_litterman and req.black_litterman.enabled and req.black_litterman.views:
            rationale += f" Black-Litterman posterior mean applied with {len(req.black_litterman.views)} view(s)."
        if req.regime and req.regime.enabled and out.get("regime"):
            rationale += f" Regime-aware tilt enabled (regime={out['regime']['regime']})."
    return OptimizationResponse(
        allocations=allocations,
        expected_return=out["expected_return"],
        volatility=out["volatility"],
        sharpe_ratio=out["sharpe_ratio"],
        regime=RegimeResponse(**out["regime"]) if out.get("regime") else None,
        explanation=explanation if isinstance(explanation, dict) else None,
        rationale=rationale,
    )


@app.post("/efficient_frontier", response_model=EfficientFrontierResponse)
def efficient_frontier_endpoint(req: EfficientFrontierRequest) -> EfficientFrontierResponse:
    try:
        bl_enabled = bool(req.black_litterman and req.black_litterman.enabled)
        bl_tau = float(req.black_litterman.tau) if req.black_litterman else 0.05
        bl_views = (
            [
                BlackLittermanViewDC(
                    symbol=v.symbol,
                    expected_return=v.expected_return,
                    excess_return=v.excess_return,
                    confidence=v.confidence,
                )
                for v in (req.black_litterman.views if req.black_litterman else [])
            ]
            if bl_enabled
            else []
        )

        regime_enabled = bool(req.regime and req.regime.enabled)
        if req.regime and req.regime.model != "simple_threshold":
            raise ValueError("Only regime.model='simple_threshold' is supported in the MVP")

        points, asset_metrics = efficient_frontier(
            req.symbols,
            n_points=req.n_points,
            allow_short=req.allow_short,
            risk_free_rate=req.risk_free_rate,
            max_weight=req.max_weight,
            use_black_litterman=bl_enabled,
            black_litterman_tau=bl_tau,
            black_litterman_views=bl_views if bl_views else None,
            use_regime=regime_enabled,
            regime_benchmark_symbol=(req.regime.benchmark_symbol if req.regime else "VTI"),
            regime_lookback_days=(req.regime.lookback_days if req.regime else 63),
            regime_bull_threshold=(req.regime.bull_threshold if req.regime else 0.02),
            regime_bear_threshold=(req.regime.bear_threshold if req.regime else -0.02),
            regime_bear_risky_mu_shift=(req.regime.bear_risky_mu_shift if req.regime else -0.03),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    out_points: List[EfficientFrontierPoint] = []
    for p in points:
        allocations = [
            Allocation(symbol=s, weight=float(p["weights"][s.strip().upper()]))
            for s in req.symbols
        ]
        out_points.append(
            EfficientFrontierPoint(
                allocations=allocations,
                expected_return=p["expected_return"],
                volatility=p["volatility"],
                sharpe_ratio=p["sharpe_ratio"],
            )
        )

    regime_resp = None
    if req.regime and req.regime.enabled:
        try:
            r = compute_regime_simple_threshold(
                benchmark_symbol=req.regime.benchmark_symbol,
                lookback_days=req.regime.lookback_days,
                bull_threshold=req.regime.bull_threshold,
                bear_threshold=req.regime.bear_threshold,
            )
            regime_resp = RegimeResponse(
                regime=r.regime,
                probability=r.probability,
                probability_bull=r.probability_bull,
                signal_return=r.signal_return,
                lookback_days=r.lookback_days,
                benchmark_symbol=r.benchmark_symbol,
                bull_threshold=r.bull_threshold,
                bear_threshold=r.bear_threshold,
            )
        except Exception:
            regime_resp = None

    asset_metrics_out = [
        AssetMetric(
            symbol=a["symbol"],
            expected_return=a["expected_return"],
            volatility=a["volatility"],
        )
        for a in asset_metrics
    ]

    return EfficientFrontierResponse(
        points=out_points,
        asset_metrics=asset_metrics_out,
        regime=regime_resp,
    )


@app.post("/stress_test", response_model=StressTestResponse)
def stress_test(req: StressTestRequest) -> StressTestResponse:
    try:
        scenarios_dc = (
            [
                StressScenarioDC(name=s.name, shock_bps=s.shock_bps, shocks=s.shocks)
                for s in req.scenarios
            ]
            if req.scenarios
            else None
        )
        out = run_stress_test(
            req.symbols,
            weights=req.weights,
            scenarios=scenarios_dc,
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    return StressTestResponse(
        symbols=out["symbols"],
        weights=out["weights"],
        portfolio_expected_return=out["portfolio_expected_return"],
        worst_case_loss=out["worst_case_loss"],
        scenarios=[StressScenarioOut(**s) for s in out["scenarios"]],
    )
