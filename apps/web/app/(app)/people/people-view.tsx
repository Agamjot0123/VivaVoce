"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Dices, UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";
import { ErrorState, LoadingCards } from "@/components/patterns/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { errorTitle } from "@/lib/api/client";
import { addPerson, usePeople, type PersonIn } from "@/lib/api/hooks";
import { date } from "@/lib/format";

const EMPTY: PersonIn = { email: "", name: "", role: "student", password: "" };

/** 12 characters without look-alikes (0/O, 1/l/I), easy to read out or copy. */
function newPassword() {
  const abc = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  return Array.from(crypto.getRandomValues(new Uint32Array(12)), (n) => abc[n % abc.length]).join("");
}

function AddPerson() {
  const qc = useQueryClient();
  const [form, setForm] = useState<PersonIn>(EMPTY);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof PersonIn) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const p = await addPerson(form);
      toast.success(`${p.name} can now sign in as ${p.email}. Share the password with them privately.`);
      setForm(EMPTY);
      qc.invalidateQueries({ queryKey: ["people"] });
    } catch (err) {
      toast.error(errorTitle(err, "Couldn't save the account"));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="grid gap-4 rounded-lg border bg-card p-4 shadow-layered-sm md:grid-cols-2">
      <h2 className="text-lg font-semibold md:col-span-2">Add a student or instructor</h2>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="p-name">Name</Label>
        <Input id="p-name" value={form.name} onChange={set("name")} required maxLength={120} autoComplete="off" />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="p-email">Email</Label>
        <Input id="p-email" type="email" value={form.email} onChange={set("email")} required autoComplete="off" />
      </div>
      <fieldset className="flex flex-col gap-1.5">
        <legend className="text-sm font-semibold">Role</legend>
        <div className="flex gap-4 pt-1.5 text-sm">
          {(["student", "instructor"] as const).map((r) => (
            <label key={r} className="flex items-center gap-2 capitalize">
              <input type="radio" name="p-role" value={r} checked={form.role === r} onChange={set("role")} className="accent-primary" />
              {r}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor="p-password">First password</Label>
        <div className="flex gap-2">
          <Input id="p-password" value={form.password} onChange={set("password")} required minLength={8} maxLength={200}
            autoComplete="new-password" aria-describedby="p-password-hint" className="font-mono" />
          <Button variant="outline" onClick={() => setForm((f) => ({ ...f, password: newPassword() }))}>
            <Dices className="size-4" aria-hidden /> Generate
          </Button>
        </div>
        <p id="p-password-hint" className="text-xs text-muted-foreground">
          At least 8 characters. They can change it after signing in. Saving an existing student&apos;s email sets a new password.
        </p>
      </div>
      <div className="md:col-span-2">
        <Button type="submit" disabled={busy}><UserPlus className="size-4" aria-hidden /> Save account</Button>
      </div>
    </form>
  );
}

export function PeopleView() {
  const people = usePeople();
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold">People</h1>
        <p className="text-sm text-muted-foreground">Everyone who can sign in. Students see only their own vivas; instructors see the whole cohort.</p>
      </div>
      <AddPerson />
      {people.isPending && <LoadingCards variant="row" />}
      {people.error && <ErrorState error={people.error} onRetry={() => people.refetch()} />}
      {people.data && (
        <div className="overflow-x-auto rounded-lg border bg-card shadow-layered-sm">
          <table className="w-full min-w-[36rem] border-collapse text-sm">
            <caption className="sr-only">Accounts</caption>
            <thead>
              <tr className="border-b text-left text-xs uppercase tracking-wide text-muted-foreground">
                <th scope="col" className="px-3 py-2 font-semibold">Name</th>
                <th scope="col" className="px-3 py-2 font-semibold">Email</th>
                <th scope="col" className="px-3 py-2 font-semibold">Role</th>
                <th scope="col" className="px-3 py-2 font-semibold">Added</th>
              </tr>
            </thead>
            <tbody>
              {people.data.map((p) => (
                <tr key={p.id} className="border-b last:border-0">
                  <th scope="row" className="px-3 py-2 text-left font-semibold">
                    {p.name} {p.is_demo && <Badge>demo</Badge>}
                  </th>
                  <td className="px-3 py-2">{p.email}</td>
                  <td className="px-3 py-2 capitalize">{p.role}</td>
                  <td className="px-3 py-2 text-muted-foreground">{date(p.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
