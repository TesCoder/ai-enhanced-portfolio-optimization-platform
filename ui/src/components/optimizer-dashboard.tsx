"use client";

import React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation } from "@tanstack/react-query";
import {
  CartesianGrid,
  Cell,
  LabelList,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Banner } from "@/components/banner";
import { useToast } from "@/components/toast";
import { apiPost } from "@/lib/api";
import { cn } from "@/lib/utils";

type Allocation = { symbol: string; weight: number };

type OptimizeRequest = {
  symbols: string[];
  target: "max_sharpe" | "min_variance";
  allow_short: boolean;
  risk_free_rate: number;
  max_weight?: number | null;
  black_litterman?: {
    enabled: boolean;
    tau: number;
    views: Array<{
      symbol: string;
      expected_return: number;
      confidence: number;
    }>;
  };
};

type OptimizationResponse = {
  allocations: Allocation[];
  expected_return: number;
  volatility: number;
  sharpe_ratio: number;
  rationale: string;
  status: string;
};

type EfficientFrontierRequest = {
  symbols: string[];
  n_points: number;
  allow_short: boolean;
  risk_free_rate: number;
  max_weight?: number | null;
  black_litterman?: OptimizeRequest["black_litterman"];
};

type EfficientFrontierPoint = {
  allocations: Allocation[];
  expected_return: number;
  volatility: number;
  sharpe_ratio: number;
};

type AssetMetric = {
  symbol: string;
  expected_return: number;
  volatility: number;
};

type EfficientFrontierResponse = {
  points: EfficientFrontierPoint[];
  asset_metrics?: AssetMetric[];
  status: string;
};

const SYMBOL_EXAMPLES: Array<{ label: string; symbols: string[] }> = [
  { label: "Balanced (6)", symbols: ["VTI", "AGG", "GLD", "EFA", "VNQ", "BIL"] },
  { label: "Core (4)", symbols: ["VTI", "AGG", "GLD", "BIL"] },
  { label: "Equity tilt (5)", symbols: ["VTI", "IWM", "EFA", "VWO", "BIL"] },
];

const SUPPORTED_SYMBOLS = [
  "VTI",
  "IWM",
  "EFA",
  "VWO",
  "VNQ",
  "GLD",
  "AGG",
  "GOVT",
  "TIP",
  "LQD",
  "HYG",
  "BIL",
] as const;

const PIE_COLORS = [
  "#7dd3fc", // sky
  "#a5b4fc", // indigo
  "#f9a8d4", // pink
  "#fbbf24", // amber
  "#34d399", // emerald
  "#fca5a5", // red
  "#c4b5fd", // purple
  "#67e8f9", // cyan
];

function parseSymbols(text: string): string[] {
  const raw = text
    .split(/[\s,]+/g)
    .map((s) => s.trim())
    .filter(Boolean)
    .map((s) => s.toUpperCase());

  const out: string[] = [];
  const seen = new Set<string>();
  for (const s of raw) {
    if (seen.has(s)) continue;
    seen.add(s);
    out.push(s);
  }
  return out;
}

function pct(x: number) {
  if (!Number.isFinite(x)) return "—";
  return `${(x * 100).toFixed(1)}%`;
}

function targetLabel(t: "max_sharpe" | "min_variance") {
  return t === "max_sharpe" ? "Max Sharpe" : "Min variance";
}

function num(x: number, digits = 2) {
  if (!Number.isFinite(x)) return "—";
  return x.toFixed(digits);
}

function friendlyError(message: string): { title: string; hint?: string } {
  const m = message.toLowerCase();

  if (m.includes("no such file or directory") || m.includes(".us.txt")) {
    return {
      title: "Missing local market data",
      hint: `This build ships with local daily data for: ${SUPPORTED_SYMBOLS.join(
        ", ",
      )}. If you enter other symbols, add their data files to the local dataset first.`,
    };
  }

  if (m.includes("no overlapping dates")) {
    return {
      title: "No overlapping history",
      hint: "Try a different symbol mix. The optimizer needs overlapping dates across all selected assets.",
    };
  }

  if (m.includes("not enough return observations")) {
    return {
      title: "Not enough history",
      hint: "Choose symbols with longer overlapping history in the local dataset (minimum window is currently 252 daily returns).",
    };
  }

  if (m.includes("view symbol not in optimization universe")) {
    return {
      title: "Black–Litterman view mismatch",
      hint: "Each view symbol must also be included in the Symbols list.",
    };
  }

  if (m.includes("confidence")) {
    return {
      title: "Invalid confidence value",
      hint: "Set confidence in (0, 1]. Example: 0.6 for moderate confidence.",
    };
  }

  return { title: "Request could not be completed" };
}

const formSchema = z.object({
  symbolsCsv: z
    .string()
    .min(1, "Enter at least one symbol.")
    .refine((v) => parseSymbols(v).length > 0, "Enter at least one valid symbol."),
  target: z.enum(["max_sharpe", "min_variance"]),
  allowShort: z.boolean(),
  riskFreeRate: z.number().finite().min(0).max(1),
  maxWeight: z.number().finite().min(0.01).max(1).optional(),
  showFrontier: z.boolean(),
  nPoints: z.number().int().min(5).max(100),
  useBlackLitterman: z.boolean(),
  blTau: z.number().finite().positive(),
  blViews: z.array(
    z.object({
      symbol: z.string().min(1, "Symbol required."),
      expectedReturn: z.number().finite(),
      confidence: z.number().finite().min(0.01).max(1),
    }),
  ),
  developerMode: z.boolean(),
});

type FormValues = z.infer<typeof formSchema>;

export function OptimizerDashboard() {
  const { toast } = useToast();

  const form = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: {
      symbolsCsv: SYMBOL_EXAMPLES[0]!.symbols.join(", "),
      target: "max_sharpe",
      allowShort: false,
      riskFreeRate: 0.02,
      maxWeight: undefined,
      showFrontier: true,
      nPoints: 25,
      useBlackLitterman: false,
      blTau: 0.05,
      blViews: [],
      developerMode: false,
    },
    mode: "onSubmit",
  });

  const blViews = useFieldArray({ control: form.control, name: "blViews" });
  const useBlackLitterman = useWatch({
    control: form.control,
    name: "useBlackLitterman",
  });
  const showFrontier = useWatch({ control: form.control, name: "showFrontier" });
  const developerMode = useWatch({ control: form.control, name: "developerMode" });

  const optimizeMutation = useMutation({
    mutationFn: (req: OptimizeRequest) =>
      apiPost<OptimizationResponse>("/optimize", req),
    onError: (e) => {
      const message = e instanceof Error ? e.message : String(e);
      toast({ variant: "destructive", title: "Optimization failed", description: message });
    },
  });

  const frontierMutation = useMutation({
    mutationFn: (req: EfficientFrontierRequest) =>
      apiPost<EfficientFrontierResponse>("/efficient_frontier", req),
    onError: (e) => {
      const message = e instanceof Error ? e.message : String(e);
      toast({ variant: "destructive", title: "Frontier failed", description: message });
    },
  });

  const resultsRef = React.useRef<HTMLElement | null>(null);
  const optimizeCache = React.useRef(new Map<string, OptimizationResponse>());
  const frontierCache = React.useRef(new Map<string, EfficientFrontierResponse>());

  const isRunning = optimizeMutation.isPending || frontierMutation.isPending;
  const [optimize, setOptimize] = React.useState<OptimizationResponse | null>(null);
  const [frontier, setFrontier] = React.useState<EfficientFrontierResponse | null>(null);
  const [lastOptimizeRequest, setLastOptimizeRequest] =
    React.useState<OptimizeRequest | null>(null);
  const [lastFrontierRequest, setLastFrontierRequest] =
    React.useState<EfficientFrontierRequest | null>(null);
  const [lastRun, setLastRun] = React.useState<{
    symbols: string[];
    target: FormValues["target"];
  } | null>(null);

  const allocationsSorted = React.useMemo(() => {
    if (!optimize) return [];
    return [...optimize.allocations].sort((a, b) => b.weight - a.weight);
  }, [optimize]);

  const pieData = React.useMemo(
    () =>
      allocationsSorted
        .filter((a) => a.weight > 0)
        .map((a) => ({ name: a.symbol, value: a.weight })),
    [allocationsSorted],
  );

  const frontierData = React.useMemo(() => {
    if (!frontier) return [];
    return [...frontier.points]
      .map((p) => ({
        volatility: p.volatility,
        expected_return: p.expected_return,
        sharpe_ratio: p.sharpe_ratio,
      }))
      .sort((a, b) => a.volatility - b.volatility);
  }, [frontier]);

  const assetPoints = React.useMemo(() => {
    if (!frontier?.asset_metrics?.length) return [];
    return [...frontier.asset_metrics]
      .map((a) => ({
        symbol: a.symbol,
        volatility: a.volatility,
        expected_return: a.expected_return,
      }))
      .sort((a, b) => a.volatility - b.volatility);
  }, [frontier]);

  const renderAssetDot = React.useCallback((props: any) => {
    const { cx, cy } = props;
    if (cx == null || cy == null) return null;
    return (
      <g>
        <circle
          cx={cx}
          cy={cy}
          r={6}
          fill="hsl(var(--foreground))"
          fillOpacity={0.9}
          stroke="hsl(var(--primary))"
          strokeWidth={1.6}
        />
      </g>
    );
  }, []);

  const renderPortfolioDot = React.useCallback((props: any) => {
    const { cx, cy } = props;
    if (cx == null || cy == null) return null;
    return (
      <g>
        <circle
          cx={cx}
          cy={cy}
          r={7}
          fill="hsl(var(--primary))"
          stroke="hsl(var(--foreground))"
          strokeWidth={2}
        />
      </g>
    );
  }, []);

  async function onSubmit(values: FormValues) {
    optimizeMutation.reset();
    frontierMutation.reset();

    const symbols = parseSymbols(values.symbolsCsv);
    setLastRun({ symbols, target: values.target });

    const blackLitterman = values.useBlackLitterman
      ? {
          enabled: true,
          tau: values.blTau,
          views: values.blViews.map((v) => ({
            symbol: v.symbol.trim().toUpperCase(),
            expected_return: v.expectedReturn,
            confidence: v.confidence,
          })),
        }
      : undefined;

    const optimizeReq: OptimizeRequest = {
      symbols,
      target: values.target,
      allow_short: values.allowShort,
      risk_free_rate: values.riskFreeRate,
      max_weight: values.maxWeight,
      black_litterman: blackLitterman,
    };

    const frontierReq: EfficientFrontierRequest = {
      symbols,
      n_points: values.nPoints,
      allow_short: values.allowShort,
      risk_free_rate: values.riskFreeRate,
      max_weight: values.maxWeight,
      black_litterman: blackLitterman,
    };

    setLastOptimizeRequest(optimizeReq);
    setLastFrontierRequest(values.showFrontier ? frontierReq : null);

    try {
      const optimizeKey = JSON.stringify(optimizeReq);
      const cachedOptimize = optimizeCache.current.get(optimizeKey);
      const out =
        cachedOptimize ?? (await optimizeMutation.mutateAsync(optimizeReq));
      setOptimize(out);
      optimizeCache.current.set(optimizeKey, out);

      toast({
        title: "Optimization complete",
        description: `Sharpe: ${num(out.sharpe_ratio, 2)} • Return: ${pct(out.expected_return)} • Vol: ${pct(out.volatility)}`,
      });

      if (values.showFrontier) {
        const frontierKey = JSON.stringify(frontierReq);
        const cachedFrontier = frontierCache.current.get(frontierKey);
        const frontierOut =
          cachedFrontier ??
          (await frontierMutation.mutateAsync(frontierReq));
        setFrontier(frontierOut);
        frontierCache.current.set(frontierKey, frontierOut);
      } else {
        setFrontier(null);
      }

      if (typeof window !== "undefined" && window.innerWidth < 1024) {
        resultsRef.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
        });
      }
    } catch {
      // Errors are surfaced via toast + inline banners.
    }
  }

  const symbolsError = form.formState.errors.symbolsCsv?.message;
  const maxWeightError = form.formState.errors.maxWeight?.message;
  const optimizeErrorMessage = optimizeMutation.error
    ? optimizeMutation.error instanceof Error
      ? optimizeMutation.error.message
      : String(optimizeMutation.error)
    : null;
  const frontierErrorMessage = frontierMutation.error
    ? frontierMutation.error instanceof Error
      ? frontierMutation.error.message
      : String(frontierMutation.error)
    : null;
  const optimizeError = optimizeErrorMessage
    ? friendlyError(optimizeErrorMessage)
    : null;
  const frontierError = frontierErrorMessage
    ? friendlyError(frontierErrorMessage)
    : null;
  const showSkeleton = isRunning && !optimize;
  const constraintsSummary = React.useMemo(() => {
    if (!lastOptimizeRequest) return null;
    const parts: string[] = [];
    parts.push(lastOptimizeRequest.allow_short ? "Shorting allowed" : "Long-only");
    if (typeof lastOptimizeRequest.max_weight === "number") {
      parts.push(`Max weight ${pct(lastOptimizeRequest.max_weight)}`);
    }
    parts.push(`Risk-free ${pct(lastOptimizeRequest.risk_free_rate)}`);
    if (lastOptimizeRequest.black_litterman?.enabled) {
      const k = lastOptimizeRequest.black_litterman.views.length;
      parts.push(`Black–Litterman on (${k} view${k === 1 ? "" : "s"})`);
    } else {
      parts.push("Black–Litterman off");
    }
    return parts.join(" • ");
  }, [lastOptimizeRequest]);

  async function copyLastResponseJson() {
    const text = JSON.stringify(
      { optimize, efficient_frontier: frontier },
      null,
      2,
    );
    try {
      await navigator.clipboard.writeText(text);
      toast({ title: "Copied JSON", description: "Results copied to clipboard." });
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      document.execCommand("copy");
      ta.remove();
      toast({ title: "Copied JSON", description: "Results copied to clipboard." });
    }
  }

  function downloadAllocationsCsv() {
    if (!optimize) return;
    const rows = [
      ["symbol", "weight"],
      ...optimize.allocations.map((a) => [a.symbol, String(a.weight)]),
    ];
    const csv = rows.map((r) => r.join(",")).join("\n");

    const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `allocations_${new Date().toISOString().replaceAll(":", "-")}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);

    toast({ title: "Downloaded CSV", description: "Allocations exported." });
  }

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <div className="grid gap-6 lg:grid-cols-[360px_1fr] lg:items-start">
        <section className="rounded-2xl border border-border bg-card p-6 shadow-sm panel-soft glass lg:sticky lg:top-24 lg:self-start">
          <h1 className="text-base font-semibold tracking-tight">Inputs</h1>
          <p className="mt-1 text-sm leading-6 text-muted-foreground">
            Pick assets + constraints, run, then inspect allocation and risk.
          </p>

          <form
            className="mt-6 space-y-5"
            onSubmit={(e) => {
              e.preventDefault();
              void form.handleSubmit(onSubmit)(e);
            }}
          >
            <div className="space-y-1.5">
              <label
                htmlFor="symbolsCsv"
                className="text-xs font-medium text-muted-foreground"
              >
                Symbols
              </label>
              <textarea
                id="symbolsCsv"
                rows={3}
                placeholder="VTI, AGG, GLD, EFA, VNQ, BIL"
                className={cn(
                  "w-full resize-none rounded-xl border bg-background px-3 py-2 text-sm",
                  "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                  "text-muted-foreground focus:text-foreground",
                  "placeholder:text-muted-foreground/60",
                )}
                {...form.register("symbolsCsv")}
              />
              {symbolsError ? (
                <div className="text-xs text-destructive">{symbolsError}</div>
              ) : null}

              <div className="mt-2 flex flex-wrap gap-2">
                {SYMBOL_EXAMPLES.map((ex) => (
                  <button
                    key={ex.label}
                    type="button"
                    className="rounded-full border border-border bg-background px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground"
                    onClick={() =>
                      form.setValue("symbolsCsv", ex.symbols.join(", "), {
                        shouldDirty: true,
                      })
                    }
                  >
                    {ex.label}
                  </button>
                ))}
              </div>

              <div className="mt-3 rounded-xl border border-border bg-background px-3 py-2 text-xs text-muted-foreground">
                <div className="text-foreground/80">Available symbols in this build</div>
                <div className="mt-1 font-mono">{SUPPORTED_SYMBOLS.join(", ")}</div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label
                  htmlFor="target"
                  className="text-xs font-medium text-muted-foreground"
                >
                  Target
                </label>
                <select
                  id="target"
                  className={cn(
                    "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                    "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                  )}
                  {...form.register("target")}
                >
                  <option value="max_sharpe">Max Sharpe</option>
                  <option value="min_variance">Min variance</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="riskFreeRate"
                  className="text-xs font-medium text-muted-foreground"
                >
                  Risk-free rate
                </label>
                <input
                  id="riskFreeRate"
                  type="number"
                  step="0.001"
                  min={0}
                  max={1}
                  className={cn(
                    "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                    "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                  )}
                  {...form.register("riskFreeRate", { valueAsNumber: true })}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <label className="flex items-center gap-2 text-sm text-muted-foreground">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[hsl(var(--primary))]"
                  {...form.register("allowShort")}
                />
                Allow short
              </label>

              <div className="space-y-1.5">
                <label
                  htmlFor="maxWeight"
                  className="text-xs font-medium text-muted-foreground"
                >
                  Max weight (optional)
                </label>
                <input
                  id="maxWeight"
                  type="number"
                  step="0.01"
                  min={0.01}
                  max={1}
                  placeholder="e.g. 0.35"
                  className={cn(
                    "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                    "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                  )}
                  {...form.register("maxWeight", {
                    setValueAs: (v) => (v === "" ? undefined : Number(v)),
                  })}
                />
                {maxWeightError ? (
                  <div className="text-xs text-destructive">{maxWeightError}</div>
                ) : null}
              </div>
            </div>

            <details className="rounded-2xl border border-border bg-background px-4 py-3">
              <summary className="cursor-pointer list-none text-sm font-medium">
                Advanced
              </summary>

              <div className="mt-4 space-y-5">
                <label className="flex items-center justify-between gap-3 text-sm">
                  <span className="text-muted-foreground">Show efficient frontier</span>
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[hsl(var(--primary))]"
                    {...form.register("showFrontier")}
                  />
                </label>

                <div className="space-y-1.5">
                  <label
                    htmlFor="nPoints"
                    className="text-xs font-medium text-muted-foreground"
                  >
                    Frontier points
                  </label>
                  <input
                    id="nPoints"
                    type="number"
                    min={5}
                    max={100}
                    step={1}
                    className={cn(
                      "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                      "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                    )}
                    {...form.register("nPoints", { valueAsNumber: true })}
                  />
                </div>

                <label className="flex items-center justify-between gap-3 text-sm">
                  <span className="text-muted-foreground">Use Black–Litterman</span>
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[hsl(var(--primary))]"
                    {...form.register("useBlackLitterman")}
                  />
                </label>

                {useBlackLitterman ? (
                  <div className="space-y-4">
                    <div className="space-y-1.5">
                      <label
                        htmlFor="blTau"
                        className="text-xs font-medium text-muted-foreground"
                      >
                        BL tau
                      </label>
                      <input
                        id="blTau"
                        type="number"
                        min={0.001}
                        step="0.001"
                        className={cn(
                          "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                          "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                        )}
                        {...form.register("blTau", { valueAsNumber: true })}
                      />
                    </div>

                    <div className="flex items-center justify-between">
                      <div className="text-xs font-medium text-muted-foreground">
                        Views
                      </div>
                      <button
                        type="button"
                        className="rounded-full border border-border bg-background px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground"
                        onClick={() =>
                          blViews.append({
                            symbol: "",
                            expectedReturn: 0.1,
                            confidence: 0.6,
                          })
                        }
                      >
                        Add view
                      </button>
                    </div>

                    {blViews.fields.length ? (
                      <div className="space-y-3">
                        {blViews.fields.map((f, idx) => (
                          <div
                            key={f.id}
                            className="grid grid-cols-[1fr_1fr_1fr_auto] gap-2"
                          >
                            <input
                              aria-label="View symbol"
                              placeholder="Symbol"
                              className={cn(
                                "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                                "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                              )}
                              {...form.register(`blViews.${idx}.symbol` as const)}
                            />
                            <input
                              aria-label="View expected return"
                              type="number"
                              step="0.01"
                              placeholder="Exp. return"
                              className={cn(
                                "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                                "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                              )}
                              {...form.register(`blViews.${idx}.expectedReturn` as const, {
                                valueAsNumber: true,
                              })}
                            />
                            <input
                              aria-label="View confidence"
                              type="number"
                              step="0.05"
                              min={0.01}
                              max={1}
                              placeholder="Conf."
                              className={cn(
                                "w-full rounded-xl border bg-background px-3 py-2 text-sm",
                                "border-input focus:outline-none focus:ring-2 focus:ring-ring",
                              )}
                              {...form.register(`blViews.${idx}.confidence` as const, {
                                valueAsNumber: true,
                              })}
                            />
                            <button
                              type="button"
                              className="rounded-xl border border-border bg-background px-3 py-2 text-xs text-muted-foreground transition-colors hover:text-foreground"
                              onClick={() => blViews.remove(idx)}
                            >
                              Remove
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="text-xs text-muted-foreground">
                        Add views to apply Black–Litterman posterior returns.
                      </div>
                    )}
                  </div>
                ) : null}

                <label className="flex items-center justify-between gap-3 text-sm">
                  <span className="text-muted-foreground">Developer mode</span>
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[hsl(var(--primary))]"
                    {...form.register("developerMode")}
                  />
                </label>
              </div>
            </details>

            <button
              type="submit"
              disabled={isRunning}
              className={cn(
                "w-full rounded-xl px-4 py-2.5 text-center text-sm font-medium transition-all duration-150",
                "btn-glow",
                isRunning ? "opacity-75" : "hover:scale-[1.01] hover:opacity-95",
              )}
            >
              {isRunning ? "Optimizing…" : "Run optimization"}
            </button>

            <div className="text-xs leading-5 text-muted-foreground">
              Research tool. Not investment advice. Outputs are estimates based on historical data.
            </div>
          </form>
        </section>

        <section
          ref={resultsRef}
          className="scroll-mt-24 rounded-2xl border border-border bg-card p-6 shadow-sm panel-soft glass"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <h2 className="text-base font-semibold tracking-tight">Results</h2>
              {isRunning ? (
                <div className="text-xs text-muted-foreground">Optimizing…</div>
              ) : null}
            </div>
            {optimize && lastRun ? (
              <div className="text-xs text-muted-foreground">
                {lastRun.symbols.length} symbol(s) • {targetLabel(lastRun.target)}
              </div>
            ) : (
              <div className="text-xs text-muted-foreground">
                Run an optimization to populate allocations.
              </div>
            )}
          </div>

          {optimize ? (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-muted-foreground">
                {constraintsSummary}
              </div>
              <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
                <button
                  type="button"
                  className="w-full rounded-full border border-border bg-background px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground sm:w-auto"
                  onClick={() => void copyLastResponseJson()}
                >
                  Copy JSON
                </button>
                <button
                  type="button"
                  className="w-full rounded-full border border-border bg-background px-3 py-1 text-xs text-muted-foreground transition-colors hover:text-foreground sm:w-auto"
                  onClick={downloadAllocationsCsv}
                >
                  Download CSV
                </button>
              </div>
            </div>
          ) : null}

          {optimizeErrorMessage ? (
            <div className="mt-4 space-y-3">
              <Banner
                variant="destructive"
                title={optimizeError?.title ?? "Optimization failed"}
                description={optimizeError?.hint}
              />
              <details className="rounded-xl border border-border bg-background p-4">
                <summary className="cursor-pointer list-none text-sm font-medium">
                  Details
                </summary>
                <pre className="mt-3 overflow-x-auto rounded-xl border border-border bg-card p-3 text-xs leading-5 text-muted-foreground">
                  {optimizeErrorMessage}
                </pre>
              </details>
            </div>
          ) : null}

          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-border bg-background p-4 panel-soft glass">
              <div className="text-xs font-medium text-muted-foreground">
                Expected return
              </div>
              <div className="mt-2 text-lg font-semibold">
                {showSkeleton ? (
                  <div className="mt-1 h-6 w-24 animate-pulse rounded bg-muted" />
                ) : optimize ? (
                  pct(optimize.expected_return)
                ) : (
                  "—"
                )}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-background p-4 panel-soft glass">
              <div className="text-xs font-medium text-muted-foreground">
                Volatility
              </div>
              <div className="mt-2 text-lg font-semibold">
                {showSkeleton ? (
                  <div className="mt-1 h-6 w-24 animate-pulse rounded bg-muted" />
                ) : optimize ? (
                  pct(optimize.volatility)
                ) : (
                  "—"
                )}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-background p-4 panel-soft glass">
              <div className="text-xs font-medium text-muted-foreground">
                Sharpe ratio
              </div>
              <div className="mt-2 text-lg font-semibold">
                {showSkeleton ? (
                  <div className="mt-1 h-6 w-16 animate-pulse rounded bg-muted" />
                ) : optimize ? (
                  num(optimize.sharpe_ratio, 2)
                ) : (
                  "—"
                )}
              </div>
            </div>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            <div className="rounded-xl border border-border bg-background p-4 panel-soft glass">
              <div className="text-xs font-medium text-muted-foreground">
                Allocation
              </div>

              <div
                className="mt-3 h-56"
                role="img"
                aria-label="Portfolio allocation pie chart"
              >
                {showSkeleton ? (
                  <div className="h-full animate-pulse rounded-xl bg-muted" />
                ) : optimize ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={pieData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={55}
                        outerRadius={80}
                        paddingAngle={2}
                      >
                        {pieData.map((_, idx) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                        <Tooltip
                          formatter={(v: unknown) =>
                            typeof v === "number" ? pct(v) : String(v)
                          }
                        />
                      </Pie>
                    </PieChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                    Run an optimization to view the allocation breakdown.
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-border bg-background p-4 panel-soft glass">
              <div className="text-xs font-medium text-muted-foreground">
                Weights
              </div>
              <div className="mt-3 overflow-hidden rounded-xl border border-border">
                <table
                  className="w-full text-left text-sm"
                  aria-label="Allocation weights table"
                >
                  <thead className="bg-secondary text-secondary-foreground">
                    <tr>
                      <th className="px-3 py-2 text-xs font-medium">Symbol</th>
                      <th className="px-3 py-2 text-right text-xs font-medium">
                        Weight
                      </th>
                    </tr>
                  </thead>
                  <tbody>
                    {showSkeleton ? (
                      Array.from({ length: 6 }).map((_, i) => (
                        <tr key={i} className="border-t border-border">
                          <td className="px-3 py-2">
                            <div className="h-4 w-14 animate-pulse rounded bg-muted" />
                          </td>
                          <td className="px-3 py-2">
                            <div className="ml-auto h-4 w-16 animate-pulse rounded bg-muted" />
                          </td>
                        </tr>
                      ))
                    ) : optimize ? (
                      allocationsSorted.map((a) => (
                        <tr key={a.symbol} className="border-t border-border">
                          <td className="px-3 py-2 font-mono text-xs">
                            {a.symbol}
                          </td>
                          <td className="px-3 py-2 text-right text-sm">
                            {pct(a.weight)}
                          </td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td
                          colSpan={2}
                          className="px-3 py-4 text-sm text-muted-foreground"
                        >
                          No results yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-border bg-background p-4 panel-soft">
            <div className="text-xs font-medium text-muted-foreground">
              Efficient frontier
            </div>
            <div
              className="mt-3 h-64"
              role="img"
              aria-label="Efficient frontier chart"
            >
              {frontier ? (
                <ResponsiveContainer width="100%" height="100%">
                  <ScatterChart margin={{ top: 10, right: 10, bottom: 10, left: 10 }}>
                    <CartesianGrid stroke="hsl(var(--border))" strokeDasharray="3 3" />
                    <XAxis
                      type="number"
                      dataKey="volatility"
                      tickFormatter={(v) => pct(Number(v))}
                      domain={["auto", "auto"]}
                      tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
                      axisLine={{ stroke: "hsl(var(--border))" }}
                      tickLine={{ stroke: "hsl(var(--border))" }}
                      label={{
                        value: "Volatility",
                        position: "insideBottom",
                        offset: -4,
                        fill: "hsl(var(--muted-foreground))",
                        fontSize: 12,
                      }}
                    />
                    <YAxis
                      type="number"
                      dataKey="expected_return"
                      tickFormatter={(v) => pct(Number(v))}
                      domain={["auto", "auto"]}
                      tick={{ fontSize: 12, fill: "hsl(var(--muted-foreground))" }}
                      axisLine={{ stroke: "hsl(var(--border))" }}
                      tickLine={{ stroke: "hsl(var(--border))" }}
                      label={{
                        value: "Expected return",
                        angle: -90,
                        position: "insideLeft",
                        fill: "hsl(var(--muted-foreground))",
                        fontSize: 12,
                      }}
                    />
                    <Tooltip
                      formatter={(v: unknown, name: unknown) => {
                        const key = String(name);
                        if (key === "expected_return" || key === "volatility") {
                          return pct(Number(v));
                        }
                        if (key === "sharpe_ratio") return num(Number(v), 2);
                        return String(v);
                      }}
                      labelFormatter={() => ""}
                    />
                    {assetPoints.length ? (
                      <Scatter
                        data={assetPoints}
                        fill="hsl(var(--foreground))"
                        name="Funds"
                        shape={renderAssetDot}
                      >
                        <LabelList dataKey="symbol" position="top" fontSize={10} />
                      </Scatter>
                    ) : null}
                    <Scatter
                      data={frontierData}
                      fill="hsl(var(--primary))"
                      line={{ stroke: "hsl(var(--primary))", strokeWidth: 2 }}
                      name="Frontier"
                    />
                    {optimize ? (
                      <Scatter
                        data={[
                          {
                            volatility: optimize.volatility,
                            expected_return: optimize.expected_return,
                            sharpe_ratio: optimize.sharpe_ratio,
                          },
                        ]}
                        fill="hsl(var(--primary))"
                        name="Portfolio"
                        shape={renderPortfolioDot}
                      />
                    ) : null}
                  </ScatterChart>
                </ResponsiveContainer>
              ) : showFrontier && isRunning ? (
                <div className="h-full animate-pulse rounded-xl bg-muted" />
              ) : (
                <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                  {showFrontier ? "Run to fetch the frontier." : "Disabled."}
                </div>
              )}
            </div>
          </div>

          {frontierErrorMessage ? (
            <div className="mt-4 space-y-3">
              <Banner
                variant="destructive"
                title={frontierError?.title ?? "Frontier failed"}
                description={frontierError?.hint}
              />
              <details className="rounded-xl border border-border bg-background p-4 panel-soft">
                <summary className="cursor-pointer list-none text-sm font-medium">
                  Details
                </summary>
                <pre className="mt-3 overflow-x-auto rounded-xl border border-border bg-card p-3 text-xs leading-5 text-muted-foreground">
                  {frontierErrorMessage}
                </pre>
              </details>
            </div>
          ) : null}

          <div className="mt-4 rounded-xl border border-border bg-background p-4 panel-soft glass">
            <div className="text-sm font-semibold">Recommended allocation</div>
            <div className="mt-1 text-sm leading-6 text-muted-foreground">
              {optimize && lastOptimizeRequest
                ? `Optimized ${targetLabel(lastOptimizeRequest.target)} portfolio across ${lastOptimizeRequest.symbols.length} asset(s). ${constraintsSummary}.`
                : "Run an optimization to generate an allocation, metrics, and (optionally) an efficient frontier."}
            </div>
          </div>

          <details className="mt-4 rounded-xl border border-border bg-background p-4 panel-soft glass">
            <summary className="cursor-pointer list-none text-sm font-medium">
              Technical details
            </summary>

            {lastOptimizeRequest ? (
              <div className="mt-3 grid gap-4 text-sm">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Symbols
                    </div>
                    <div className="mt-1 font-mono text-xs text-muted-foreground">
                      {lastOptimizeRequest.symbols.join(", ")}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Target
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {targetLabel(lastOptimizeRequest.target)}
                    </div>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Constraints
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {lastOptimizeRequest.allow_short
                        ? "Shorting allowed"
                        : "Long-only"}
                      {typeof lastOptimizeRequest.max_weight === "number"
                        ? ` • Max weight ${pct(lastOptimizeRequest.max_weight)}`
                        : ""}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Risk-free rate
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {pct(lastOptimizeRequest.risk_free_rate)}
                    </div>
                  </div>
                </div>

                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Black–Litterman
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {lastOptimizeRequest.black_litterman?.enabled
                        ? `Enabled • tau ${num(lastOptimizeRequest.black_litterman.tau, 3)} • ${lastOptimizeRequest.black_litterman.views.length} view(s)`
                        : "Disabled"}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">
                      Frontier
                    </div>
                    <div className="mt-1 text-xs text-muted-foreground">
                      {lastFrontierRequest
                        ? `Enabled • ${lastFrontierRequest.n_points} points`
                        : "Disabled"}
                    </div>
                  </div>
                </div>
              </div>
            ) : (
              <div className="mt-3 text-sm text-muted-foreground">
                Run an optimization to see the exact settings used.
              </div>
            )}
          </details>

          {developerMode ? (
            <div className="mt-4 grid gap-3">
              <details className="rounded-xl border border-border bg-background p-2 panel-soft">
                <summary className="cursor-pointer list-none text-sm font-medium">
                  Developer: last request
                </summary>
                <pre className="mt-3 overflow-x-auto rounded-xl border border-border bg-card p-3 text-xs leading-5">
                  {JSON.stringify(
                    {
                      optimize: lastOptimizeRequest,
                      efficient_frontier: lastFrontierRequest,
                    },
                    null,
                    2,
                  )}
                </pre>
              </details>

              <details className="rounded-xl border border-border bg-background p-4 panel-soft">
                <summary className="cursor-pointer list-none text-sm font-medium">
                  Developer: last response
                </summary>
                <pre className="mt-3 overflow-x-auto rounded-xl border border-border bg-card p-3 text-xs leading-5">
                  {JSON.stringify(
                    { optimize, efficient_frontier: frontier },
                    null,
                    2,
                  )}
                </pre>
              </details>
            </div>
          ) : null}

          {optimize ? (
            <div className="mt-4 text-xs text-muted-foreground">
              {optimize.rationale}
            </div>
          ) : null}
        </section>
      </div>
    </main>
  );
}

