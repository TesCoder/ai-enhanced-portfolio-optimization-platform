from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
import sys
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

# Allow running the script from anywhere (absolute path, different cwd).
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _post_json(url: str, payload: dict[str, Any], *, timeout_s: float = 15.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=timeout_s) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw)


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate a static efficient frontier PNG from the API.")
    ap.add_argument(
        "--base-url",
        default="http://127.0.0.1:8000",
        help="FastAPI base URL (start the server first). Default: %(default)s",
    )
    ap.add_argument(
        "--symbols",
        default="VTI,AGG,GLD,EFA,VNQ,BIL",
        help="Comma-separated symbols. Default: %(default)s",
    )
    ap.add_argument("--n-points", type=int, default=25, help="Number of frontier points. Default: %(default)s")
    ap.add_argument("--allow-short", action="store_true", help="Allow short selling (default: long-only).")
    ap.add_argument("--risk-free-rate", type=float, default=0.02, help="Annual risk-free rate. Default: %(default)s")
    ap.add_argument("--max-weight", type=float, default=None, help="Optional max weight cap per asset.")
    ap.add_argument(
        "--no-asset-points",
        action="store_true",
        help="Do not plot individual asset points (symbol-level return/volatility).",
    )
    ap.add_argument(
        "--no-asset-labels",
        action="store_true",
        help="Do not label individual asset points (useful when plotting many symbols).",
    )
    ap.add_argument(
        "--label",
        default="manual",
        help="Label for the output filename (e.g., 'test', 'manual'). Default: %(default)s",
    )
    ap.add_argument(
        "--out",
        default=None,
        help="Optional explicit output path (PNG). If omitted, saves to outputs/frontier_<label>_<YYYYMMDD_HHMMSS>.png",
    )
    args = ap.parse_args()

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    if not symbols:
        raise SystemExit("No symbols provided")

    url = args.base_url.rstrip("/") + "/efficient_frontier"
    payload: dict[str, Any] = {
        "symbols": symbols,
        "n_points": int(args.n_points),
        "allow_short": bool(args.allow_short),
        "risk_free_rate": float(args.risk_free_rate),
        "max_weight": args.max_weight,
    }

    try:
        data = _post_json(url, payload)
    except URLError as e:
        raise SystemExit(
            f"Failed to reach {url}. Start the API first:\n"
            f"  uvicorn service.app:app --reload\n\n"
            f"Error: {e}"
        ) from e

    points = data.get("points", [])
    if not isinstance(points, list) or not points:
        raise SystemExit(f"Unexpected response shape from {url}: {data}")

    xs = [float(p["volatility"]) for p in points]
    ys = [float(p["expected_return"]) for p in points]

    try:
        import matplotlib.pyplot as plt  # type: ignore
        from matplotlib.ticker import PercentFormatter  # type: ignore
    except Exception as e:
        raise SystemExit(
            "matplotlib is required to render frontier.png.\n"
            "Install it with:\n"
            "  pip install matplotlib\n"
        ) from e

    if args.out:
        out_path = Path(args.out)
        if not out_path.is_absolute():
            out_path = REPO_ROOT / out_path
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = REPO_ROOT / "outputs" / f"frontier_{args.label}_{ts}.png"

    out_path.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(8, 5), dpi=160)
    ax = fig.add_subplot(111)
    ax.plot(xs, ys, "-o", linewidth=1.75, markersize=3.5, label="Efficient frontier")

    # Optionally overlay the individual assets (symbol-level mu and vol) so the user can see
    # where each fund sits relative to the frontier.
    title = "Efficient frontier (annualized)"
    if not args.no_asset_points:
        try:
            import numpy as np

            from market_data.estimation import estimate_mu_sigma

            est = estimate_mu_sigma(symbols, annualize=True, min_observations=252)
            mu = est.mu.reindex(symbols).to_numpy(dtype=float)
            sigma = est.sigma.reindex(index=symbols, columns=symbols).to_numpy(dtype=float)
            vols = np.sqrt(np.maximum(np.diag(sigma), 0.0))

            ax.scatter(vols, mu, s=28, marker="o", alpha=0.9, label="Individual funds")

            if not args.no_asset_labels and len(symbols) <= 30:
                for sym, x, y in zip(symbols, vols, mu):
                    ax.annotate(
                        sym,
                        (float(x), float(y)),
                        textcoords="offset points",
                        xytext=(6, 4),
                        fontsize=8,
                        color="#0b1220",
                    )

            start = est.prices.index.min()
            end = est.prices.index.max()
            if start is not None and end is not None:
                title = f"Efficient frontier ({start:%b %Y} - {end:%b %Y})"
        except Exception as e:
            print(f"Warning: could not compute local asset points for labeling: {e}")

    ax.set_title(title)
    ax.set_xlabel("Standard deviation (annualized)")
    ax.set_ylabel("Expected return (annualized)")
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.grid(True, alpha=0.25)
    ax.legend(frameon=False, loc="best")

    fig.tight_layout()
    fig.savefig(out_path, bbox_inches="tight")
    print(f"Saved: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

