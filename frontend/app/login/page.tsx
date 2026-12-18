"use client";

import { useState, type FormEvent } from "react";
import { useSession } from "@/components/shell";
import { Badge, Button, ErrorNote, Field } from "@/components/ui";
import { api } from "@/lib/api";
import { CLAIM } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import type { EvidenceState } from "@/lib/types";

const EXAMPLE: { claim: string; state: EvidenceState; reason: string }[] = [
  { claim: "I added the password reset.", state: "verified", reason: "auth.py contains it." },
  { claim: "All tests pass.", state: "contradicted", reason: "The test run shows 1 failure." },
  { claim: "The site is live.", state: "unverified", reason: "There is no URL to open." },
];

export default function LoginPage() {
  const { setUser } = useSession();
  const [creating, setCreating] = useState(false);
  const { busy, error, run } = useAction();

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email"));
    const password = String(form.get("password"));
    void run(async () => setUser(await (creating ? api.register : api.login)(email, password)));
  };

  return (
    <div className="grid items-center gap-10 md:grid-cols-[1.2fr_1fr] md:gap-16">
      <section>
        <h1>An agent says it is done. Check the evidence.</h1>
        <p className="mt-4 max-w-prose text-lg">
          Enter the task, the agent&apos;s answer and the proof. You get a report that shows what is proven,
          what is not, and what to do next.
        </p>
        <ul className="rows mt-8" aria-label="Example">
          {EXAMPLE.map(({ claim, state, reason }) => (
            <li key={claim} className="flex flex-wrap items-center justify-between gap-2">
              <span>
                <span className="block font-semibold">&ldquo;{claim}&rdquo;</span>
                <span className="text-mute">{reason}</span>
              </span>
              <Badge {...CLAIM[state]} />
            </li>
          ))}
        </ul>
      </section>
      <form onSubmit={submit} className="grid gap-5 rounded-lg bg-panel p-6">
        <h2>{creating ? "Create an account" : "Sign in"}</h2>
        <Field label="Email address">
          <input name="email" type="email" autoComplete="username" required maxLength={254} />
        </Field>
        <Field label="Password" hint={creating ? "At least 12 characters" : undefined}>
          <input
            name="password"
            type="password"
            autoComplete={creating ? "new-password" : "current-password"}
            required
            minLength={creating ? 12 : undefined}
            maxLength={128}
          />
        </Field>
        <ErrorNote message={error} />
        <Button type="submit" look="main" busy={busy}>
          {creating ? "Create account" : "Sign in"}
        </Button>
        <button
          type="button"
          className="min-h-11 cursor-pointer underline"
          onClick={() => setCreating(!creating)}
        >
          {creating ? "I already have an account" : "Create an account"}
        </button>
      </form>
    </div>
  );
}
