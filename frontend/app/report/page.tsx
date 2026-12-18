"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { useSession } from "@/components/shell";
import { Badge, Button, ErrorNote, Loading } from "@/components/ui";
import { api } from "@/lib/api";
import { CLAIM, CRITERION, formatDate, KIND, RISK, STATUS } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Report } from "@/lib/types";

function List({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <section>
      <h2 className="mb-2">{title}</h2>
      <ul className="rows">
        {items.map((item, index) => (
          <li key={index} className="break-words">
            {item}
          </li>
        ))}
      </ul>
    </section>
  );
}

function EvidenceLinks({ ids, report }: { ids: string[]; report: Report }) {
  const found = report.evidence.filter((item) => ids.includes(item.id));
  if (found.length === 0) return null;
  return (
    <p className="mt-1 text-sm">
      Evidence:{" "}
      {found.map((item, index) => (
        <span key={item.id}>
          {index > 0 && ", "}
          <a href={`#evidence-${item.id}`} className="break-all underline">
            {item.name}
          </a>
        </span>
      ))}
    </p>
  );
}

const AI_STATUS: Record<string, string> = {
  not_configured: "No AI provider is set up. This result comes from the rules only.",
  unavailable: "The AI provider did not answer. This result comes from the rules only.",
  rejected: "The AI answer was not usable, so it was ignored.",
  completed: "The AI opinion can ask for a human review. It cannot improve a result.",
};
const OPINION: Record<string, string> = {
  satisfied: "Looks satisfied",
  not_satisfied: "Doubts this",
  unclear: "Unclear",
};

function AiReview({ report }: { report: Report }) {
  const review = report.ai_review;
  const texts = new Map(report.criteria.map((item) => [item.id, item.text]));
  return (
    <section>
      <h2 className="mb-2">AI review</h2>
      <p>{AI_STATUS[review.status]}</p>
      {review.opinions.length > 0 && (
        <ul className="rows mt-3">
          {review.opinions.map((item) => (
            <li key={item.criterion_id}>
              <span className="font-semibold">{OPINION[item.opinion]}:</span> {texts.get(item.criterion_id)}
              <span className="block text-mute">{item.reason}</span>
            </li>
          ))}
        </ul>
      )}
      {[...review.contradictions, ...review.missing].map((text, index) => (
        <p key={index} className="mt-2">
          {text}
        </p>
      ))}
    </section>
  );
}

function ReportView() {
  const id = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const canEdit = useSession().user?.role !== "viewer";
  const { data, error, reload } = useLoad(id, () => api.verification(id));
  const again = useAction();
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!data || data.id !== id) return <Loading label="Loading the report" />;
  const { report } = data;
  const status = STATUS[report.status];
  const passed = report.criteria.filter((item) => item.status === "passed").length;

  return (
    <div className="grid gap-10">
      <section className="verdict" data-tone={status.tone}>
        <p className="text-ink">
          <Link href={`/tasks/view?id=${report.task_id}`} className="underline">
            {report.title}
          </Link>
        </p>
        <div className="mt-3 flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
          <div>
            <h1>{status.label}</h1>
            <p className="mt-2 max-w-prose text-lg text-ink">{report.summary}</p>
          </div>
          <p className="text-ink">
            <span className="block text-6xl font-extrabold leading-none">{report.completion_score}%</span>
            <span>
              {passed} of {report.criteria.length} criteria passed
            </span>
          </p>
        </div>
      </section>

      <div className="flex flex-wrap items-center gap-2">
        {canEdit && (
          <Button
            look="main"
            busy={again.busy}
            onClick={() =>
              again.run(async () => {
                const result = await api.verify(report.task_id);
                router.push(`/report?id=${result.id}`);
              })
            }
          >
            {again.busy ? "Working…" : "Run again"}
          </Button>
        )}
        <a className="button" href={api.exportLink(id, "pdf")} download>
          Download PDF
        </a>
        <a className="button" href={api.exportLink(id, "json")} download>
          Download JSON
        </a>
        <span className="text-mute">{formatDate(report.verified_at)}</span>
      </div>
      <ErrorNote message={again.error} />

      <div className="grid gap-10 lg:grid-cols-[1.4fr_1fr]">
        <div className="grid content-start gap-10">
          <section>
            <h2 className="mb-2">Acceptance criteria</h2>
            {report.criteria.length === 0 && <p>This task has no acceptance criteria.</p>}
            <ul className="rows">
              {report.criteria.map((item) => (
                <li key={item.id}>
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <span className="min-w-0 flex-1 basis-56 break-words font-semibold">{item.text}</span>
                    <Badge {...CRITERION[item.status]} />
                  </div>
                  <p className="break-words text-mute">{item.reason}</p>
                  <EvidenceLinks ids={item.evidence_ids} report={report} />
                </li>
              ))}
            </ul>
          </section>
          {report.claims.length > 0 && (
            <section>
              <h2 className="mb-2">What the agent claims</h2>
              <ul className="rows">
                {report.claims.map((claim, index) => (
                  <li key={index}>
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <span className="min-w-0 flex-1 basis-56 break-words">&ldquo;{claim.text}&rdquo;</span>
                      <Badge {...CLAIM[claim.state]} />
                    </div>
                    <p className="break-words text-mute">{claim.reason}</p>
                  </li>
                ))}
              </ul>
            </section>
          )}
          <List title="Contradictions" items={report.contradictions} />
        </div>
        <div className="grid content-start gap-10">
          <List title="Next actions" items={report.next_actions} />
          <section>
            <h2 className="mb-2">Risk</h2>
            <Badge {...RISK[report.risk.level]} />
            <ul className="mt-3 grid gap-2">
              {report.risk.reasons.map((reason, index) => (
                <li key={index} className="break-words">
                  {reason}
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h2 className="mb-2">Evidence</h2>
            {report.evidence.length === 0 && <p>No evidence was attached.</p>}
            <ul className="rows">
              {report.evidence.map((item) => (
                <li key={item.id} id={`evidence-${item.id}`}>
                  <span className="break-all font-semibold">{item.name}</span>
                  <span className="block text-sm text-mute">
                    {KIND[item.kind]}, {item.observed ? "checked by this server" : "submitted"}
                  </span>
                  <p className="break-words">{item.detail}</p>
                  {item.problems.map((problem, index) => (
                    <p key={index} className="break-words text-mute">
                      {problem}
                    </p>
                  ))}
                </li>
              ))}
            </ul>
          </section>
          <AiReview report={report} />
          <details>
            <summary className="cursor-pointer py-2 font-semibold">Original task and response</summary>
            <p className="long-text mt-2">{report.original_task}</p>
            {report.expected_outcome && <p className="long-text mt-4">{report.expected_outcome}</p>}
            <p className="long-text mt-4 border-t border-line pt-4">
              {report.agent_response || "No response."}
            </p>
          </details>
        </div>
      </div>
    </div>
  );
}

export default function ReportPage() {
  return (
    <Suspense fallback={<Loading label="Loading the report" />}>
      <ReportView />
    </Suspense>
  );
}
