export type Role = "admin" | "member" | "viewer";
export type Status =
  | "completed"
  | "completed_with_errors"
  | "partially_completed"
  | "failed"
  | "false_completion"
  | "needs_human_review";
export type CriterionStatus = "passed" | "partial" | "failed" | "unverified";
export type EvidenceState = "verified" | "partially_verified" | "unverified" | "contradicted";
export type EvidenceKind =
  "test_results" | "log" | "source_file" | "diff" | "document" | "url" | "http_check" | "commit" | "image";
export type Risk = "low" | "medium" | "high";

export interface User {
  id: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}
export interface Session {
  user: User;
  csrf_token: string;
}
export interface CriterionInput {
  text: string;
  weight: number;
}
export interface TaskInput {
  title: string;
  description: string;
  expected_outcome: string;
  criteria: CriterionInput[];
}
export interface Evidence {
  id: string;
  kind: EvidenceKind;
  name: string;
  url: string | null;
  size: number;
  created_at: string;
}
export interface TaskSummary {
  id: string;
  title: string;
  agent_name: string;
  latest_status: Status | null;
  latest_score: number | null;
  changed_since_verified: boolean;
  created_at: string;
  updated_at: string;
}
export interface Task extends TaskSummary {
  description: string;
  expected_outcome: string;
  agent_response: string;
  criteria: (CriterionInput & { id: string })[];
  evidence: Evidence[];
}
export interface TaskPage {
  items: TaskSummary[];
  total: number;
  page: number;
  page_size: number;
}
export interface VerificationSummary {
  id: string;
  task_id: string;
  status: Status;
  score: number;
  created_at: string;
}
export interface Report {
  task_id: string;
  title: string;
  original_task: string;
  expected_outcome: string;
  agent_name: string;
  agent_response: string;
  status: Status;
  completion_score: number;
  summary: string;
  criteria: {
    id: string;
    text: string;
    weight: number;
    status: CriterionStatus;
    evidence_state: EvidenceState;
    evidence_ids: string[];
    reason: string;
  }[];
  claims: { text: string; state: EvidenceState; evidence_ids: string[]; reason: string }[];
  contradictions: string[];
  evidence: {
    id: string;
    kind: EvidenceKind;
    name: string;
    observed: boolean;
    detail: string;
    problems: string[];
  }[];
  risk: { level: Risk; reasons: string[] };
  next_actions: string[];
  ai_review: {
    status: string;
    model: string | null;
    opinions: { criterion_id: string; opinion: string; reason: string }[];
    contradictions: string[];
    missing: string[];
    detail: string;
  };
  verified_at: string;
}
export interface Verification extends VerificationSummary {
  report: Report;
}
export interface Dashboard {
  total_tasks: number;
  evaluated: number;
  completed: number;
  partial: number;
  failed: number;
  needs_review: number;
  unverified_claims: number;
  recent: (VerificationSummary & { title: string })[];
  trend: { day: string; completed: number; other: number }[];
}
export interface ApiToken {
  id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
}
export interface AuditEvent {
  id: string;
  actor_id: string | null;
  action: string;
  target: string;
  ip: string;
  created_at: string;
}
