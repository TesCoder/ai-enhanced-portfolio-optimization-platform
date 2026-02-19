import { DOCS_BASE_URL, GITHUB_REPO_URL } from "@/lib/config";

export default function AboutPage() {
  return (
    <main className="mx-auto max-w-5xl px-6 py-10">
      <div className="grid gap-6 lg:grid-cols-[1fr_360px] lg:items-start">
        <section className="rounded-2xl border border-border bg-card p-6 shadow-sm">
          <h1 className="text-2xl font-semibold tracking-tight">About</h1>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            This project explores portfolio allocation using classical
            optimization (Markowitz mean-variance) with planned extensions for
            more stable inputs and more realistic risk handling.
          </p>

          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-xl border border-border bg-background p-4">
              <div className="text-xs font-medium text-muted-foreground">
                Today
              </div>
              <div className="mt-2 text-sm">
                Markowitz optimization + efficient frontier endpoints.
              </div>
            </div>
            <div className="rounded-xl border border-border bg-background p-4">
              <div className="text-xs font-medium text-muted-foreground">
                Next
              </div>
              <div className="mt-2 text-sm">
                Black–Litterman, robustification, regimes, and stress testing.
              </div>
            </div>
          </div>
        </section>

        <aside className="rounded-2xl border border-border bg-card p-6 shadow-sm">
          <h2 className="text-sm font-semibold tracking-tight">
            Docs & resources
          </h2>
          <ul className="mt-3 space-y-2 text-sm">
            <li>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`${DOCS_BASE_URL}/README.md`}
                target="_blank"
                rel="noreferrer"
              >
                Docs index
              </a>
            </li>
            <li>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`${DOCS_BASE_URL}/about-markowitz-mean-variance-optimizer.md`}
                target="_blank"
                rel="noreferrer"
              >
                Markowitz mean-variance optimization
              </a>
            </li>
            <li>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`${DOCS_BASE_URL}/about-robust-optimization.md`}
                target="_blank"
                rel="noreferrer"
              >
                Robust optimization
              </a>
            </li>
            <li>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`${DOCS_BASE_URL}/about-black-litterman.md`}
                target="_blank"
                rel="noreferrer"
              >
                Black–Litterman (planned)
              </a>
            </li>
            <li>
              <a
                className="text-primary underline-offset-4 hover:underline"
                href={`${DOCS_BASE_URL}/architecture.svg`}
                target="_blank"
                rel="noreferrer"
              >
                Architecture diagram
              </a>
            </li>
          </ul>

          <div className="mt-6">
            <div className="text-xs font-medium text-muted-foreground">
              Repo
            </div>
            <a
              className="mt-2 inline-block text-sm text-primary underline-offset-4 hover:underline"
              href={GITHUB_REPO_URL}
              target="_blank"
              rel="noreferrer"
            >
              {GITHUB_REPO_URL.replace("https://", "")}
            </a>
          </div>
        </aside>
      </div>
    </main>
  );
}

