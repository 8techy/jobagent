import type { BoardStatus, ManualStatus } from "@jobagent/shared";

export const COLUMNS: { id: BoardStatus; title: string; manual: boolean }[] = [
  { id: "inbox", title: "Inbox", manual: true },
  { id: "prepare", title: "Prepare", manual: true },
  // Agent-driven: cards land here from the orchestrator, never by dragging.
  { id: "needs_you", title: "Needs you", manual: false },
  { id: "ready_to_submit", title: "Ready to submit", manual: false },
  { id: "applied", title: "Applied", manual: true },
  { id: "interview", title: "Interview", manual: true },
  { id: "closed", title: "Closed", manual: true },
];

export function isManual(status: BoardStatus): status is ManualStatus {
  return COLUMNS.some((c) => c.id === status && c.manual);
}

export const STATE_LABELS: Record<string, string> = {
  queued: "Queued",
  fetching_jd: "Reading the job description",
  tailoring: "Tailoring resume",
  discovering_form: "Opening the application",
  drafting_answers: "Drafting answers",
  awaiting_answers: "Waiting for your answers",
  filling_form: "Filling the form",
  awaiting_human: "Needs your help",
  awaiting_submit_approval: "Waiting for your approval",
  submitting: "Submitting",
  submitted: "Submitted",
  failed: "Failed",
  cancelled: "Cancelled",
};

export const AWAITING_REASONS: Record<string, string> = {
  manual_url: "Couldn't find the real application link. Open the posting and paste the apply URL.",
  captcha: "Waiting on a CAPTCHA.",
  login: "Waiting on a login.",
};
