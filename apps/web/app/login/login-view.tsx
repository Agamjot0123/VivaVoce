"use client";

import { GraduationCap, Presentation } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api, errorTitle } from "@/lib/api/client";
import { signedIn, useDemoLogin, type User } from "@/lib/api/hooks";
import { BRAND } from "@/lib/brand";
import { useQueryClient } from "@tanstack/react-query";
import { DEMO_NOTICE, IS_DEMO } from "@/lib/demo";


export function LoginView() {
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next") || "/vivas";
  const demo = useDemoLogin();
  const qc = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);

  const go = () => router.push(next.startsWith("/") ? next : "/vivas");

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      signedIn(qc, await api<User>("/api/v1/auth/login", { method: "POST", json: { email, password } }));
      go();
    } catch (err) {
      setError(errorTitle(err, "Sign-in failed"));
    }
  };

  return (
    <Card className="w-full max-w-md">
      <CardHeader>
        <CardTitle className="text-2xl">Sign in to {BRAND.name}</CardTitle>
        <CardDescription>{BRAND.tagline}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        {IS_DEMO && (
          <div className="flex flex-col gap-3">
            <Button size="lg" onClick={() => demo.mutate("student", { onSuccess: go })} disabled={demo.isPending}>
              <GraduationCap className="size-5" aria-hidden /> Continue as Arjun (student)
            </Button>
            <Button size="lg" variant="outline" onClick={() => demo.mutate("instructor", { onSuccess: go })} disabled={demo.isPending}>
              <Presentation className="size-5" aria-hidden /> Continue as Prof. Iyer (instructor)
            </Button>
            <p className="text-xs text-muted-foreground">{DEMO_NOTICE}</p>
          </div>
        )}
        <form onSubmit={submit} className="flex flex-col gap-3 border-t pt-6">
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="password">Password</Label>
            <Input id="password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          {error && <p role="alert" className="text-sm text-danger">{error}</p>}
          <Button type="submit" variant="secondary">Sign in</Button>
        </form>
      </CardContent>
    </Card>
  );
}
