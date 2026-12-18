"use client";

import Link from "next/link";
import { useDeferredValue, useState } from "react";
import { Badge, Button, Empty, ErrorNote, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, STATUS } from "@/lib/format";
import { useLoad } from "@/lib/hooks";
import type { Status } from "@/lib/types";

export default function TasksPage() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<Status | "">("");
  const [page, setPage] = useState(1);
  const q = useDeferredValue(search.trim());
  const { data, error, reload } = useLoad(`${page}|${status}|${q}`, () => api.tasks({ q, status, page }));
  const pages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <>
      <PageTitle title="Tasks">
        <Link href="/tasks/new" className="button" data-look="main">
          New task
        </Link>
      </PageTitle>
      <div className="mb-5 flex flex-wrap gap-3">
        <input
          type="search"
          aria-label="Search by title"
          placeholder="Search by title"
          className="flex-1 basis-56"
          maxLength={100}
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
        />
        <select
          aria-label="Result"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as Status | "");
            setPage(1);
          }}
        >
          <option value="">All results</option>
          {Object.entries(STATUS).map(([value, { label }]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>
      <ErrorNote message={error} retry={reload} />
      {!data && !error && <Loading label="Loading tasks" />}
      {data && data.total === 0 && (
        <Empty title={q || status ? "No matching tasks" : "No tasks yet"}>
          {q || status ? "Change the search or the filter." : "Create a task to verify what an agent did."}
        </Empty>
      )}
      {data && data.total > 0 && (
        <ul className="rows">
          {data.items.map((task) => (
            <li key={task.id} className="flex flex-wrap items-center justify-between gap-2">
              <span className="min-w-0">
                <Link href={`/tasks/view?id=${task.id}`} className="font-semibold underline">
                  {task.title}
                </Link>
                <span className="block text-sm text-mute">
                  {task.agent_name && `${task.agent_name}, `}changed {formatDate(task.updated_at)}
                </span>
              </span>
              <span className="flex items-center gap-3">
                {task.latest_status ? (
                  <>
                    <span className="font-bold">{task.latest_score}%</span>
                    <Badge {...STATUS[task.latest_status]} />
                  </>
                ) : (
                  <span className="text-mute">Not verified yet</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && (
        <nav aria-label="Pages" className="mt-5 flex items-center gap-3">
          <Button disabled={page <= 1} onClick={() => setPage(page - 1)}>
            Previous
          </Button>
          <span>
            Page {page} of {pages}
          </span>
          <Button disabled={page >= pages} onClick={() => setPage(page + 1)}>
            Next
          </Button>
        </nav>
      )}
    </>
  );
}
