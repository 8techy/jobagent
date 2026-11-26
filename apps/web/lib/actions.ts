"use server";

import type { BoardCard, ManualStatus } from "@jobagent/shared";
import { revalidatePath } from "next/cache";
import { ApiError, apiFetch } from "@/lib/api";

export type ActionResult<T> = { ok: true; data: T } | { ok: false; error: string };

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 422) return "That doesn't look right. Check the value and try again.";
    if (err.status === 404) return "Not found (it may have been removed).";
    return `Request failed (${err.status}).`;
  }
  return "Something went wrong. Try again.";
}

export async function moveCard(cardId: string, status: ManualStatus): Promise<ActionResult<BoardCard>> {
  try {
    const card = await apiFetch<BoardCard>(`/board/${encodeURIComponent(cardId)}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    return { ok: true, data: card };
  } catch (err) {
    return { ok: false, error: errorMessage(err) };
  }
}

export async function addToBoard(formData: FormData): Promise<void> {
  const jobId = String(formData.get("job_id") ?? "");
  await apiFetch<BoardCard>("/board", { method: "POST", body: JSON.stringify({ job_id: jobId }) });
  revalidatePath("/jobs");
  revalidatePath("/");
}

export async function addCustomJob(
  _prev: ActionResult<BoardCard> | null,
  formData: FormData,
): Promise<ActionResult<BoardCard>> {
  const url = String(formData.get("url") ?? "").trim();
  const title = String(formData.get("title") ?? "").trim() || undefined;
  try {
    const card = await apiFetch<BoardCard>("/jobs/custom", {
      method: "POST",
      body: JSON.stringify({ url, title }),
    });
    revalidatePath("/");
    return { ok: true, data: card };
  } catch (err) {
    return { ok: false, error: errorMessage(err) };
  }
}
