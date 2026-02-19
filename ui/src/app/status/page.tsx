import { API_BASE_URL } from "@/lib/config";
import { Banner } from "@/components/banner";

export const dynamic = "force-dynamic";

type HealthResponse = {
  status?: string;
};

export default async function StatusPage() {
  let health: HealthResponse | null = null;
  let error: string | null = null;

  try {
    const res = await fetch(`${API_BASE_URL}/health`, { cache: "no-store" });
    if (!res.ok) throw new Error(`Backend responded with HTTP ${res.status}`);
    health = (await res.json()) as HealthResponse;
  } catch (e) {
    error = e instanceof Error ? e.message : String(e);
  }

  const isOk = !error && health?.status === "ok";

  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <section className="rounded-2xl border border-border bg-card p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Status</h1>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Backend: <span className="font-mono">{API_BASE_URL}</span>
            </p>
          </div>

          <div
            className={[
              "rounded-full px-3 py-1 text-xs font-medium",
              isOk
                ? "bg-secondary text-secondary-foreground"
                : "bg-destructive text-destructive-foreground",
            ].join(" ")}
          >
            {isOk ? "Healthy" : "Unreachable"}
          </div>
        </div>

        <div className="mt-6">
          {isOk ? (
            <Banner
              title="Backend is healthy"
              description="FastAPI responded successfully to GET /health."
            />
          ) : (
            <Banner
              variant="destructive"
              title="Backend is unreachable"
              description={error ?? "Unknown error."}
            />
          )}
        </div>

        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <div className="rounded-xl border border-border bg-background p-4">
            <div className="text-xs font-medium text-muted-foreground">
              Health check
            </div>
            <div className="mt-2 text-sm">
              <span className="font-mono">GET /health</span>
            </div>
          </div>
          <div className="rounded-xl border border-border bg-background p-4">
            <div className="text-xs font-medium text-muted-foreground">
              Tip
            </div>
            <div className="mt-2 text-sm text-muted-foreground">
              Start the API with{" "}
              <span className="font-mono">uvicorn service.app:app --reload</span>
              , then reload this page.
            </div>
          </div>
        </div>

        <div className="mt-6">
          <div className="text-xs font-medium text-muted-foreground">
            Response
          </div>
          <pre className="mt-2 overflow-x-auto rounded-xl border border-border bg-background p-4 text-xs leading-5">
            {error
              ? `Error: ${error}`
              : JSON.stringify(health ?? {}, null, 2)}
          </pre>
        </div>
      </section>
    </main>
  );
}

