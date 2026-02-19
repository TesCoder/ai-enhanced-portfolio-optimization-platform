# UI (Next.js)

This folder contains the Next.js front-end for the **AI-Enhanced Portfolio Optimization Platform**.

## Stack
- **Next.js (App Router)** + **React** + **TypeScript**
- **Tailwind CSS v4** (tokenized theme in `src/app/globals.css`)
- **Recharts** (charts: allocation + efficient frontier)
- **React Hook Form + Zod** (forms + validation)
- **TanStack Query** (API calls + caching)
- **Radix UI** (accessible UI primitives)

## Local development

```bash
cd ui
npm install
npm run dev
```

Open `http://localhost:3000`.

## Environment variables
Copy `.env.example` to `.env.local` and adjust as needed:

- **`NEXT_PUBLIC_API_BASE_URL`**: FastAPI base URL (default `http://127.0.0.1:8000`)
- **`NEXT_PUBLIC_GITHUB_REPO_URL`**: GitHub repo URL (used for docs links on `/about`)

These values are read in `src/lib/config.ts`.

## Routes
- **`/`**: home (inputs + results layout)
- **`/about`**: project overview + links to repo docs
- **`/status`**: backend health check (`GET /health`)

## Features (current)
- Runs optimization via `POST /optimize` and displays allocations + metrics
- Optional efficient frontier via `POST /efficient_frontier`
- Optional Black–Litterman toggle (tau + absolute views)
- Export: copy raw JSON and download allocations CSV
- Developer mode: raw request/response JSON (collapsed by default)

## Scripts
- `npm run dev`
- `npm run lint`
- `npm run build`
- `npm run start`

## Notes
- Bootstrapped with `create-next-app` (App Router + Tailwind).
