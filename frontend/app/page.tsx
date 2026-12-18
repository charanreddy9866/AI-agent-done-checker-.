"use client";

import Link from "next/link";
import { TrendChart } from "@/components/trend-chart";
import { Badge, Empty, ErrorNote, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, STATUS, type Tone } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Dashboard } from "@/lib/types";

function Results({ data }: { data: Dashboard }) {
  const groups: { label: string; count: number; tone: Tone }[] = [
    { label: "Completed", count: data.completed, tone: "good" },
    { label: "Partially completed", count: data.partial, tone: "warn" },
    { label: "Failed or falsely reported", count: data.failed, tone: "bad" },
    { label: "Needs human review", count: data.needs_review, tone: "plain" },
  ];
  return (
    <section aria-label="Results">
      <p className="mb-4 text-lg">
        {data.completed} of {data.evaluated} verified tasks are really done.
      </p>
      <ul className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {groups.map(({ label, count, tone }) => (
          <li key={label} data-tone={tone} className="rounded-lg p-4">
            <span className="block text-4xl font-extrabold">{count}</span>
            <span className="text-ink">{label}</span>
          </li>
        ))}
      </ul>
      <dl className="mt-4 flex flex-wrap gap-x-8 gap-y-2">
        {[
          ["Tasks", data.total_tasks],
          ["Not verified yet", data.total_tasks - data.evaluated],
          ["Agent claims without evidence", data.unverified_claims],
        ].map(([label, value]) => (
          <div key={label} className="flex gap-2">
            <dt className="text-mute">{label}</dt>
            <dd className="font-bold">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

export default function OverviewPage() {
  const { data, error, reload } = useLoad("dashboard", api.dashboard);
  return (
    <>
      <PageTitle title="Overview">
        <Link href="/tasks/new" className="button" data-look="main">
          New task
        </Link>
      </PageTitle>
      <ErrorNote message={error} retry={reload} />
      {!data && !error && <Loading label="Loading the overview" />}
      {data && data.total_tasks === 0 && (
        <Empty title="No tasks yet">
          Create a task, add what the agent said, attach the evidence and run the verification.
        </Empty>
      )}
      {data && data.total_tasks > 0 && (
        <div className="grid gap-10">
          <Results data={data} />
          <div className="grid gap-10 lg:grid-cols-2">
            <section>
              <h2 className="mb-3">Verifications in the last 14 days (UTC)</h2>
              <TrendChart data={data.trend} />
            </section>
            <section>
              <h2 className="mb-3">Recent verifications</h2>
              {data.recent.length === 0 ? (
                <Empty title="No verifications yet">Open a task and run the verification.</Empty>
              ) : (
                <ul className="rows">
                  {data.recent.map((item) => (
                    <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
                      <span className="min-w-0">
                        <Link href={`/report?id=${item.id}`} className="font-semibold underline">
                          {item.title}
                        </Link>
                        <span className="block text-sm text-mute">{formatDate(item.created_at)}</span>
                      </span>
                      <Badge {...STATUS[item.status]} />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </div>
      )}
    </>
  );
}
