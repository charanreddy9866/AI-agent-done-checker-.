"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { EvidencePanel } from "@/components/evidence-panel";
import { useSession } from "@/components/shell";
import { Badge, Button, ConfirmButton, Empty, ErrorNote, Field, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, STATUS } from "@/lib/format";
import { useAction, useLoad } from "@/lib/hooks";
import type { Task } from "@/lib/types";

function AgentResult({ task, canEdit, onChange }: { task: Task; canEdit: boolean; onChange: () => void }) {
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  if (!canEdit) return <p className="long-text">{task.agent_response || "No response yet."}</p>;
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    void run(async () => {
      await api.submitResult(task.id, String(form.get("agent")), String(form.get("response")));
      setSaved(true);
      onChange();
    });
  };
  return (
    <form onSubmit={submit} onChange={() => setSaved(false)} className="grid gap-4">
      <Field label="Agent name (optional)">
        <input name="agent" maxLength={80} defaultValue={task.agent_name} />
      </Field>
      <Field label="Final response">
        <textarea name="response" required rows={7} maxLength={50000} defaultValue={task.agent_response} />
      </Field>
      <ErrorNote message={error} />
      <div className="flex items-center gap-3">
        <Button type="submit" busy={busy}>
          Save response
        </Button>
        <span role="status">{saved && "Saved"}</span>
      </div>
    </form>
  );
}

function History({ id, version }: { id: string; version: string }) {
  const { data, error, reload } = useLoad(`${id}${version}`, () => api.history(id));
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!data) return <Loading label="Loading the history" />;
  if (data.length === 0)
    return <Empty title="Not verified yet">Reports appear here after each verification.</Empty>;
  return (
    <ul className="rows">
      {data.map((item) => (
        <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
          <Link href={`/report?id=${item.id}`} className="underline">
            {formatDate(item.created_at)}
          </Link>
          <span className="flex items-center gap-3">
            <span className="font-bold">{item.score}%</span>
            <Badge {...STATUS[item.status]} />
          </span>
        </li>
      ))}
    </ul>
  );
}

function TaskView() {
  const id = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const canEdit = useSession().user?.role !== "viewer";
  const { data: task, error, reload } = useLoad(id, () => api.task(id));
  const action = useAction();
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!task || task.id !== id) return <Loading label="Loading the task" />;

  const verify = () =>
    action.run(async () => {
      const result = await api.verify(id);
      router.push(`/report?id=${result.id}`);
    });
  const remove = () =>
    action.run(async () => {
      await api.deleteTask(id);
      router.push("/tasks");
    });

  return (
    <>
      <PageTitle title={task.title}>
        {canEdit && (
          <>
            <Button look="main" busy={action.busy} onClick={verify}>
              {action.busy ? "Working…" : "Run verification"}
            </Button>
            <Link href={`/tasks/edit?id=${id}`} className="button">
              Edit
            </Link>
            <ConfirmButton
              label="Delete"
              question="Delete this task, its evidence and its reports?"
              busy={action.busy}
              onConfirm={remove}
            />
          </>
        )}
      </PageTitle>
      <div className="grid gap-10">
        <ErrorNote message={action.error} />
        {task.changed_since_verified && (
          <p className="note" data-tone="warn">
            The task changed after the last verification. Run it again for a current result.
          </p>
        )}
        <div className="grid gap-10 lg:grid-cols-2">
          <section className="grid content-start gap-6">
            <div>
              <h2 className="mb-2">Task</h2>
              <p className="long-text">{task.description}</p>
            </div>
            {task.expected_outcome && (
              <div>
                <h2 className="mb-2">Expected outcome</h2>
                <p className="long-text">{task.expected_outcome}</p>
              </div>
            )}
            <div>
              <h2 className="mb-2">Acceptance criteria</h2>
              {task.criteria.length === 0 ? (
                <Empty title="No criteria yet">Without criteria, the result is always a human review.</Empty>
              ) : (
                <ol className="rows">
                  {task.criteria.map((item) => (
                    <li key={item.id} className="flex justify-between gap-3">
                      <span className="min-w-0 break-words">{item.text}</span>
                      {item.weight > 1 && (
                        <span className="shrink-0 text-sm text-mute">Weight {item.weight}</span>
                      )}
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </section>
          <section>
            <h2 className="mb-2">Agent response</h2>
            <AgentResult task={task} canEdit={canEdit} onChange={reload} />
          </section>
          <section>
            <h2 className="mb-2">Evidence</h2>
            <EvidencePanel task={task} canEdit={canEdit} onChange={reload} />
          </section>
          <section>
            <h2 className="mb-2">Verification history</h2>
            <History id={id} version={task.updated_at} />
          </section>
        </div>
      </div>
    </>
  );
}

export default function TaskPage() {
  return (
    <Suspense fallback={<Loading label="Loading the task" />}>
      <TaskView />
    </Suspense>
  );
}
