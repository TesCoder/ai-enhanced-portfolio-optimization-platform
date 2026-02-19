import React from "react";

import { cn } from "@/lib/utils";

type BannerVariant = "default" | "destructive";

const VARIANT_STYLES: Record<BannerVariant, string> = {
  default: "border-border bg-secondary text-secondary-foreground",
  destructive: "border-destructive/30 bg-destructive text-destructive-foreground",
};

export function Banner({
  title,
  description,
  variant = "default",
  className,
}: {
  title: string;
  description?: string;
  variant?: BannerVariant;
  className?: string;
}) {
  return (
    <div className={cn("rounded-2xl border px-4 py-3", VARIANT_STYLES[variant], className)}>
      <div className="text-sm font-semibold">{title}</div>
      {description ? (
        <div className="mt-1 text-sm opacity-90">{description}</div>
      ) : null}
    </div>
  );
}

