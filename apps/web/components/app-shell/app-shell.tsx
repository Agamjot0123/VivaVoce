"use client";

import { GraduationCap, LogOut, Menu, Plus, UserRound, Users } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { ThemePicker } from "@/components/patterns/theme-picker";
import { LoadingCards } from "@/components/patterns/states";
import { ApiError } from "@/lib/api/client";
import { useDemoLogin, useLogout, useMe } from "@/lib/api/hooks";
import { BRAND } from "@/lib/brand";
import { cn } from "@/lib/utils";
import { IS_DEMO } from "@/lib/demo";


function Logo() {
  return (
    <Link href="/" className="flex items-center gap-2 font-semibold">
      <span className="flex size-7 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">VV</span>
      {BRAND.name}
    </Link>
  );
}

function Nav({ role, onNavigate }: { role: string; onNavigate?: () => void }) {
  const path = usePathname();
  const items = [
    { href: "/vivas", label: role === "instructor" ? "All vivas" : "My vivas", icon: GraduationCap },
    ...(role === "student" ? [{ href: "/vivas/new", label: "New viva", icon: Plus }] : []),
    ...(role === "instructor" ? [{ href: "/cohort", label: "Cohort", icon: Users }] : []),
  ];
  return (
    <nav aria-label="Main" className="flex flex-col gap-1">
      {items.map(({ href, label, icon: Icon }) => {
        const active = path === href;
        return (
          <Link key={href} href={href} onClick={onNavigate} aria-current={active ? "page" : undefined}
            className={cn("flex items-center gap-2 rounded-md px-3 py-2 text-sm", active ? "bg-primary/10 font-semibold text-primary" : "hover:bg-muted")}>
            <Icon className="size-4" aria-hidden /> {label}
          </Link>
        );
      })}
    </nav>
  );
}

function RoleSwitcher({ role }: { role: string }) {
  const login = useDemoLogin();
  const router = useRouter();
  if (!IS_DEMO) return null;
  return (
    <div role="group" aria-label="Demo role" className="flex rounded-md border p-0.5 text-xs">
      {(["student", "instructor"] as const).map((r) => (
        <button key={r} type="button" aria-pressed={role === r}
          onClick={() => login.mutate(r, { onSuccess: () => router.push("/vivas") })}
          className={cn("rounded px-2 py-1 font-semibold capitalize", role === r ? "bg-primary text-primary-foreground" : "hover:bg-muted")}>
          {r}
        </button>
      ))}
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const me = useMe();
  const router = useRouter();
  const path = usePathname();
  const logout = useLogout();
  const [menu, setMenu] = useState(false);
  const focus = path.endsWith("/room");

  useEffect(() => {
    if (me.error instanceof ApiError && me.error.problem.status === 401) router.replace(`/login?next=${encodeURIComponent(path)}`);
  }, [me.error, path, router]);

  // Signed out: show a skeleton while redirecting, so the page never flashes its own 401 error.
  if (me.error) return <div className="mx-auto w-full max-w-6xl p-6"><LoadingCards /></div>;
  const user = me.data;
  // While the user loads (always, during prerender) the shell and the page still render, so the page is part of the
  // static shell and Next can validate it for instant navigation; only the user-specific bits wait.

  if (focus) return <div className="flex min-h-dvh flex-col">{children}</div>;

  return (
    <div className="flex min-h-dvh">
      <aside className="no-print sticky top-0 hidden h-dvh w-60 shrink-0 flex-col gap-6 border-r p-4 md:flex">
        <Logo />
        {user ? <Nav role={user.role} /> : <div className="flex flex-col gap-2"><Skeleton className="h-9" /><Skeleton className="h-9" /></div>}
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print flex h-14 items-center gap-3 border-b px-4 md:px-6">
          <Button variant="ghost" size="icon" className="md:hidden" aria-label="Open menu" onClick={() => setMenu(true)}>
            <Menu className="size-5" />
          </Button>
          <div className="md:hidden"><Logo /></div>
          <div className="ml-auto flex items-center gap-3">
            <ThemePicker />
            {user ? (
              <>
                <RoleSwitcher role={user.role} />
                <span className="hidden items-center gap-1 text-sm sm:flex"><UserRound className="size-4" aria-hidden />{user.name}</span>
              </>
            ) : <Skeleton className="h-8 w-48" />}
            <Button variant="ghost" size="icon" aria-label="Sign out"
              onClick={() => logout.mutate(undefined, { onSuccess: () => router.push("/login") })}>
              <LogOut className="size-4" />
            </Button>
          </div>
        </header>
        <main id="main" className="mx-auto w-full max-w-6xl flex-1 px-4 py-4 md:px-6 md:py-6">{children}</main>
      </div>
      <Dialog open={menu} onClose={() => setMenu(false)} title="Menu" side="bottom">
        {user && <Nav role={user.role} onNavigate={() => setMenu(false)} />}
      </Dialog>
    </div>
  );
}
