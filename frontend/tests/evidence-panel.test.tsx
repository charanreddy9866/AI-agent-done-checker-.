import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { EvidencePanel } from "@/components/evidence-panel";
import { api } from "@/lib/api";
import type { Evidence, Task } from "@/lib/types";

const item: Evidence = {
  id: "e1",
  kind: "log",
  name: "run.log",
  url: null,
  size: 10,
  created_at: "2026-01-01T00:00:00Z",
};
const task = (evidence: Evidence[]): Task => ({
  id: "t1",
  title: "T",
  description: "D",
  expected_outcome: "",
  agent_name: "",
  agent_response: "",
  criteria: [],
  evidence,
  latest_status: null,
  latest_score: null,
  changed_since_verified: false,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
});

it("uploads a file with the guessed kind", async () => {
  const upload = vi.spyOn(api, "upload").mockResolvedValue(item);
  const onChange = vi.fn();
  render(<EvidencePanel task={task([])} canEdit onChange={onChange} />);
  expect(screen.getByText("No evidence yet")).toBeInTheDocument();
  const file = new File(["+++ b/a"], "change.diff");
  await userEvent.upload(screen.getByLabelText(/^File/), file);
  await userEvent.click(screen.getByRole("button", { name: "Add evidence" }));
  expect(upload).toHaveBeenCalledWith("t1", "diff", file);
  expect(onChange).toHaveBeenCalledOnce();
});

it("asks before it deletes", async () => {
  const remove = vi.spyOn(api, "deleteEvidence").mockResolvedValue(undefined);
  render(<EvidencePanel task={task([item])} canEdit onChange={vi.fn()} />);
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(remove).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  await userEvent.click(screen.getByRole("button", { name: "Delete" }));
  expect(remove).toHaveBeenCalledWith("t1", "e1");
});

it("hides every change from viewers", () => {
  render(<EvidencePanel task={task([item])} canEdit={false} onChange={vi.fn()} />);
  expect(screen.getByRole("link", { name: "run.log" })).toBeInTheDocument();
  expect(screen.queryByRole("button")).not.toBeInTheDocument();
});
