import { Suspense } from "react";
import { PageTransition } from "@/components/motion/page-transition";
import { LoginView } from "./login-view";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <main className="flex min-h-dvh items-center justify-center p-6">
      <PageTransition>
        <Suspense fallback={null}>
          <LoginView />
        </Suspense>
      </PageTransition>
    </main>
  );
}
