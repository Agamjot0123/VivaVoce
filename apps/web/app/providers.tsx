"use client";

import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MotionConfig } from "motion/react";
import { useState, type ReactNode } from "react";
import { toast, Toaster } from "sonner";
import { SpotlightTracker } from "@/components/motion/spotlight-tracker";
import { ApiError } from "@/lib/api/client";
import { useAppearance } from "@/lib/theme";

export function Providers({ children }: { children: ReactNode }) {
  const [qc] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { staleTime: 10_000, retry: 1, refetchOnWindowFocus: false } },
        mutationCache: new MutationCache({
          onError: (err) => {
            const p = err instanceof ApiError ? err.problem : null;
            toast.error(p?.title ?? "Something went wrong", {
              description: p ? `${p.detail ?? ""}${p.request_id ? ` (ref ${p.request_id})` : ""}` : String(err),
            });
          },
        }),
      }),
  );
  return (
    <QueryClientProvider client={qc}>
      <MotionConfig reducedMotion="user">{children}</MotionConfig>
      <ThemedToaster />
      <SpotlightTracker />
    </QueryClientProvider>
  );
}

function ThemedToaster() {
  const { dark } = useAppearance();
  return <Toaster richColors position="top-center" theme={dark ? "dark" : "light"} />;
}
