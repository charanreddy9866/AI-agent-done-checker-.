import type { CriterionStatus, EvidenceKind, EvidenceState, Risk, Status } from "./types";

export type Tone = "good" | "warn" | "bad" | "plain";

export const STATUS: Record<Status, { label: string; tone: Tone }> = {
  completed: { label: "Completed", tone: "good" },
  completed_with_errors: { label: "Completed with errors", tone: "warn" },
  partially_completed: { label: "Partially completed", tone: "warn" },
  failed: { label: "Failed", tone: "bad" },
  false_completion: { label: "Reported done, but not done", tone: "bad" },
  needs_human_review: { label: "Needs human review", tone: "plain" },
};
export const CRITERION: Record<CriterionStatus, { label: string; tone: Tone }> = {
  passed: { label: "Passed", tone: "good" },
  partial: { label: "Partial", tone: "warn" },
  failed: { label: "Failed", tone: "bad" },
  unverified: { label: "Unverified", tone: "plain" },
};
export const CLAIM: Record<EvidenceState, { label: string; tone: Tone }> = {
  verified: { label: "Verified", tone: "good" },
  partially_verified: { label: "Partially verified", tone: "warn" },
  unverified: { label: "Unverified", tone: "plain" },
  contradicted: { label: "Contradicted", tone: "bad" },
};
export const RISK: Record<Risk, { label: string; tone: Tone }> = {
  low: { label: "Low risk", tone: "good" },
  medium: { label: "Medium risk", tone: "warn" },
  high: { label: "High risk", tone: "bad" },
};
export const KIND: Record<EvidenceKind, string> = {
  test_results: "Test results",
  log: "Log",
  source_file: "Source file",
  diff: "Diff",
  document: "Document",
  url: "URL",
  http_check: "HTTP response",
  commit: "Push output",
  image: "Image",
};

const dateTime = new Intl.DateTimeFormat("en", { dateStyle: "medium", timeStyle: "short" });
const shortDay = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" });

export const formatDate = (value: string) => dateTime.format(new Date(value));
export const formatDay = (day: string) => shortDay.format(new Date(`${day}T00:00:00Z`));
export const formatSize = (bytes: number) =>
  bytes < 1000
    ? `${bytes} bytes`
    : bytes < 1_000_000
      ? `${Math.round(bytes / 1000)} kB`
      : `${(bytes / 1_000_000).toFixed(1)} MB`;

/** Picks the most likely kind from a file name. The user can still change it. */
export function guessKind(name: string): EvidenceKind {
  const file = name.toLowerCase();
  if (/\.(png|jpe?g)$/.test(file)) return "image";
  if (/\.(diff|patch)$/.test(file)) return "diff";
  if (/\.(md|markdown|rst|adoc)$/.test(file)) return "document";
  if (/(test|junit|pytest|jest|vitest).*\.(txt|log|xml|json)$/.test(file)) return "test_results";
  if (/\.(log|txt)$/.test(file)) return "log";
  return "source_file";
}
