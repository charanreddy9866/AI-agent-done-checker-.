import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { TaskForm } from "@/components/task-form";
import { api, ApiError } from "@/lib/api";

const type = async (label: string, text: string) => userEvent.type(screen.getByLabelText(label), text);

it("submits the task with its criteria and leaves out empty rows", async () => {
  const onSubmit = vi.fn().mockResolvedValue(undefined);
  render(<TaskForm submitLabel="Create task" onSubmit={onSubmit} />);
  await type("Title", "Reset");
  await type("What was the agent asked to do?", "Add a reset");
  await userEvent.click(screen.getByRole("button", { name: "Add criterion" }));
  await userEvent.click(screen.getByRole("button", { name: "Add criterion" }));
  await type("Criterion 1", "All tests pass");
  await userEvent.selectOptions(screen.getAllByLabelText("Weight")[0]!, "3");
  await userEvent.click(screen.getByRole("button", { name: "Create task" }));
  expect(onSubmit).toHaveBeenCalledWith({
    title: "Reset",
    description: "Add a reset",
    expected_outcome: "",
    criteria: [{ text: "All tests pass", weight: 3 }],
  });
});

it("adds suggested criteria once", async () => {
  vi.spyOn(api, "suggest").mockResolvedValue({ source: "rules", criteria: ["All tests pass"] });
  render(<TaskForm submitLabel="Create task" onSubmit={vi.fn()} />);
  await type("What was the agent asked to do?", "Make tests pass");
  const find = screen.getByRole("button", { name: "Find criteria in the task" });
  await userEvent.click(find);
  expect(await screen.findByDisplayValue("All tests pass")).toBeInTheDocument();
  await userEvent.click(find);
  expect(await screen.findByText("No new criteria found in the task.")).toBeInTheDocument();
  expect(screen.getAllByDisplayValue("All tests pass")).toHaveLength(1);
});

it("shows the error and keeps the input when saving fails", async () => {
  const onSubmit = vi.fn().mockRejectedValue(new ApiError(409, "You can have up to 200 tasks."));
  render(<TaskForm submitLabel="Create task" onSubmit={onSubmit} />);
  await type("Title", "Reset");
  await type("What was the agent asked to do?", "Add a reset");
  await userEvent.click(screen.getByRole("button", { name: "Create task" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("You can have up to 200 tasks.");
  expect(screen.getByLabelText("Title")).toHaveValue("Reset");
});
