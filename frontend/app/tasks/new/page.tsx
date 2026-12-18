"use client";

import { useRouter } from "next/navigation";
import { TaskForm } from "@/components/task-form";
import { PageTitle } from "@/components/ui";
import { api } from "@/lib/api";

export default function NewTaskPage() {
  const router = useRouter();
  return (
    <>
      <PageTitle title="New task" />
      <TaskForm
        submitLabel="Create task"
        onSubmit={async (input) => {
          const task = await api.createTask(input);
          router.push(`/tasks/view?id=${task.id}`);
        }}
      />
    </>
  );
}
