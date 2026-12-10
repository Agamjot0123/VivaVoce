import { Suspense } from "react";
import { AppShell } from "@/components/app-shell/app-shell";
import { LoadingCards } from "@/components/patterns/states";

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<div className="mx-auto w-full max-w-6xl p-6"><LoadingCards /></div>}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
