"use client";

import * as RadixToast from "@radix-ui/react-toast";
import { X } from "lucide-react";
import React from "react";

import { cn } from "@/lib/utils";

type ToastVariant = "default" | "destructive";

type ToastData = {
  id: string;
  title: string;
  description?: string;
  variant: ToastVariant;
};

type ToastInput = {
  id?: string;
  title: string;
  description?: string;
  variant?: ToastVariant;
};

type ToastContextValue = {
  toast: (input: ToastInput) => string;
  dismiss: (id: string) => void;
};

const ToastContext = React.createContext<ToastContextValue | null>(null);

function createId() {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}_${Math.random().toString(16).slice(2)}`;
}

export function AppToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = React.useState<ToastData[]>([]);

  const dismiss = React.useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = React.useCallback(
    (input: ToastInput) => {
      const id = input.id ?? createId();
      const data: ToastData = {
        id,
        title: input.title,
        description: input.description,
        variant: input.variant ?? "default",
      };

      setToasts((prev) => [...prev.slice(-2), data]);
      return id;
    },
    [setToasts],
  );

  const value = React.useMemo(() => ({ toast, dismiss }), [toast, dismiss]);

  return (
    <RadixToast.Provider swipeDirection="right" duration={5000}>
      <ToastContext.Provider value={value}>
        {children}

        {toasts.map((t) => (
          <RadixToast.Root
            key={t.id}
            defaultOpen
            onOpenChange={(open) => {
              if (!open) dismiss(t.id);
            }}
            className={cn(
              "relative w-full max-w-sm rounded-2xl border px-4 py-3 shadow-lg",
              "bg-card text-foreground border-border",
              t.variant === "destructive" &&
                "bg-destructive text-destructive-foreground border-destructive/30",
            )}
          >
            <div className="grid gap-1 pr-8">
              <RadixToast.Title className="text-sm font-semibold">
                {t.title}
              </RadixToast.Title>
              {t.description ? (
                <RadixToast.Description
                  className={cn(
                    "text-sm",
                    t.variant === "destructive"
                      ? "text-destructive-foreground/90"
                      : "text-muted-foreground",
                  )}
                >
                  {t.description}
                </RadixToast.Description>
              ) : null}
            </div>

            <RadixToast.Close asChild>
              <button
                type="button"
                aria-label="Close"
                className={cn(
                  "absolute right-2 top-2 inline-flex h-8 w-8 items-center justify-center rounded-xl transition-colors",
                  t.variant === "destructive"
                    ? "text-destructive-foreground/80 hover:text-destructive-foreground"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <X className="h-4 w-4" />
              </button>
            </RadixToast.Close>
          </RadixToast.Root>
        ))}

        <RadixToast.Viewport className="fixed right-4 top-20 z-[100] flex w-[360px] max-w-[calc(100vw-2rem)] flex-col gap-2 outline-none" />
      </ToastContext.Provider>
    </RadixToast.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = React.useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used within AppToastProvider");
  return ctx;
}

