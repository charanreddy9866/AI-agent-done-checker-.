"use client";

import { CircleCheck, CircleDashed, CircleX, TriangleAlert } from "lucide-react";
import { useState, type ComponentProps, type ReactNode } from "react";
import type { Tone } from "@/lib/format";

const ICON = { good: CircleCheck, warn: TriangleAlert, bad: CircleX, plain: CircleDashed };

export function Badge({ label, tone }: { label: string; tone: Tone }) {
  const Icon = ICON[tone];
  return (
    <span className="badge" data-tone={tone}>
      <Icon size={15} aria-hidden />
      {label}
    </span>
  );
}

export function Button({
  look = "plain",
  busy = false,
  children,
  ...rest
}: ComponentProps<"button"> & { look?: "main" | "plain" | "danger"; busy?: boolean }) {
  return (
    <button
      type="button"
      {...rest}
      className="button"
      data-look={look}
      aria-disabled={busy || undefined}
      disabled={rest.disabled || busy}
    >
      {children}
    </button>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="font-semibold">{label}</span>
      {hint && <span className="block text-sm text-mute">{hint}</span>}
      <span className="mt-1.5 block">{children}</span>
    </label>
  );
}

export function ErrorNote({ message, retry }: { message?: string; retry?: () => void }) {
  if (!message) return null;
  return (
    <div role="alert" className="note" data-tone="bad">
      <p>{message}</p>
      {retry && <Button onClick={retry}>Try again</Button>}
    </div>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <div role="status" className="grid gap-3">
      <span className="sr-only">{label}</span>
      <div className="skeleton h-28" />
      <div className="skeleton h-12" />
      <div className="skeleton h-12" />
    </div>
  );
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line px-5 py-10 text-center">
      <p className="text-lg font-semibold">{title}</p>
      <div className="mx-auto mt-2 max-w-md text-mute">{children}</div>
    </div>
  );
}

/** Asks once more before something is deleted. */
export function ConfirmButton({
  label,
  question,
  busy,
  onConfirm,
}: {
  label: string;
  question: string;
  busy?: boolean;
  onConfirm: () => void;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) return <Button onClick={() => setAsking(true)}>{label}</Button>;
  return (
    <span role="group" aria-label={question} className="inline-flex flex-wrap items-center gap-2">
      <span>{question}</span>
      <Button look="danger" busy={busy} onClick={onConfirm} autoFocus>
        Delete
      </Button>
      <Button onClick={() => setAsking(false)}>Cancel</Button>
    </span>
  );
}

export function PageTitle({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
      <h1>{title}</h1>
      <div className="flex flex-wrap items-center gap-2">{children}</div>
    </div>
  );
}
