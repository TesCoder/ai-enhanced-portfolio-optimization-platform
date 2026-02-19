import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import { DOCS_BASE_URL, GITHUB_REPO_URL } from "@/lib/config";

import { Providers } from "./providers";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AI Portfolio Optimizer",
  description:
    "Portfolio allocation prototype: Markowitz mean-variance optimization now, with Black–Litterman and robust extensions planned.",
};

function BrandMark() {
  return (
    <div
      aria-hidden="true"
      className="relative h-9 w-9 overflow-hidden rounded-xl bg-gradient-to-br from-indigo-500 via-sky-500 to-emerald-400 shadow-sm ring-1 ring-black/10 dark:ring-white/10"
    >
      <svg
        viewBox="0 0 36 36"
        className="absolute inset-0 h-full w-full"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* subtle grid */}
        <path
          d="M0 12H36M0 24H36M12 0V36M24 0V36"
          stroke="white"
          strokeOpacity="0.14"
          strokeWidth="1"
        />

        {/* trend line */}
        <path
          d="M6 24L14 18L20 20L30 10"
          stroke="white"
          strokeOpacity="0.92"
          strokeWidth="2.4"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <circle cx="30" cy="10" r="2.3" fill="white" fillOpacity="0.95" />

        {/* baseline volume bars */}
        <path
          d="M7 29V27M11 29V25M15 29V26M19 29V24M23 29V26M27 29V23"
          stroke="white"
          strokeOpacity="0.28"
          strokeWidth="1.6"
          strokeLinecap="round"
        />
      </svg>
    </div>
  );
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body
        className={`${geistSans.variable} ${geistMono.variable} antialiased bg-background text-foreground`}
      >
        <header className="sticky top-0 z-50 border-b border-border bg-background/80 backdrop-blur">
          <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
            <Link href="/" className="flex items-center gap-3">
              <BrandMark />
              <div className="leading-tight">
                <div className="text-sm font-semibold tracking-tight">
                  AI Portfolio Optimizer
                </div>
                <div className="text-xs text-muted-foreground">
                  Markowitz now • BL / regimes / stress planned
                </div>
              </div>
            </Link>

            <div className="flex items-center gap-5">
              <nav className="flex items-center gap-4 text-sm">
                <Link
                  href="/"
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  Home
                </Link>
                <Link
                  href="/about"
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  About
                </Link>
                <Link
                  href="/status"
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  Status
                </Link>
                <a
                  href={`${DOCS_BASE_URL}/README.md`}
                  target="_blank"
                  rel="noreferrer"
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  Docs
                </a>
                <a
                  href={GITHUB_REPO_URL}
                  target="_blank"
                  rel="noreferrer"
                  className="text-muted-foreground transition-colors hover:text-foreground"
                >
                  GitHub
                </a>
              </nav>

              <div className="hidden text-xs text-muted-foreground sm:block">
                Research tool. Not investment advice.
              </div>
            </div>
          </div>
        </header>

        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
