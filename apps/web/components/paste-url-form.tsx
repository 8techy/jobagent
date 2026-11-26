"use client";

import { useActionState, useEffect, useRef } from "react";
import { addCustomJob } from "@/lib/actions";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export function PasteUrlForm() {
  const [state, action, pending] = useActionState(addCustomJob, null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (state?.ok) formRef.current?.reset();
  }, [state]);

  return (
    <form ref={formRef} action={action} className="flex flex-wrap items-end gap-2">
      <div className="min-w-64 flex-1">
        <label htmlFor="paste-url" className="text-xs font-medium text-muted-foreground">
          Add any job by URL
        </label>
        <Input id="paste-url" name="url" type="url" required placeholder="https://boards.greenhouse.io/…" />
      </div>
      <div className="w-56">
        <label htmlFor="paste-title" className="text-xs font-medium text-muted-foreground">
          Title (optional)
        </label>
        <Input id="paste-title" name="title" maxLength={300} placeholder="Software Engineer Intern" />
      </div>
      <Button type="submit" disabled={pending}>
        {pending ? "Adding…" : "Add to Inbox"}
      </Button>
      <p role="status" aria-live="polite" className="w-full text-sm">
        {state?.ok === false && <span className="text-red-600">{state.error}</span>}
        {state?.ok && (
          <span className="text-muted-foreground">
            Added {state.data.job.company} – {state.data.job.title}.
          </span>
        )}
      </p>
    </form>
  );
}
