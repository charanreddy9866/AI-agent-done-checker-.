"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { TaskForm } from "@/components/task-form";
import { ErrorNote, Loading, PageTitle } from "@/components/ui";
import { api } from "@/lib/api";
import { useLoad } from "@/lib/hooks";

function EditTask() {
  const id = useSearchParams().get("id") ?? "";
  const router = useRouter();
  const { data, error, reload } = useLoad(id, () => api.task(id));
  if (error) return <ErrorNote message={error} retry={reload} />;
  if (!data) return <Loading label="Loading the task" />;
  return (
    <TaskForm
      initial={data}
      submitLabel="Save changes"
      onSubmit={async (input) => {
        await api.updateTask(id, input);
        router.push(`/tasks/view?id=${id}`);
      }}
    />
  );
}

export default function EditTaskPage() {
  return (
    <>
      <PageTitle title="Edit task" />
      <Suspense fallback={<Loading label="Loading the task" />}>
        <EditTask />
      </Suspense>
    </>
  );
}
