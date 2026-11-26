import type { JobFacets, JobList, Me } from "@jobagent/shared";
import Link from "next/link";
import { AppHeader } from "@/components/app-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { addToBoard } from "@/lib/actions";
import { apiFetch } from "@/lib/api";

export const dynamic = "force-dynamic";

const PAGE = 50;
const KEYS = ["q", "ats", "location", "term", "category"] as const;
type Params = Partial<Record<(typeof KEYS)[number] | "page", string>>;

function query(params: Params, overrides: Params = {}): string {
  const merged = { ...params, ...overrides };
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(merged)) if (v) qs.set(k, v);
  return qs.toString();
}

export default async function JobsPage({ searchParams }: { searchParams: Promise<Params> }) {
  const params = await searchParams;
  const page = Math.max(1, Number(params.page ?? 1) || 1);
  const api = new URLSearchParams({ limit: String(PAGE), offset: String((page - 1) * PAGE) });
  for (const k of KEYS) {
    const v = params[k]?.trim();
    if (v) api.set(k, v);
  }
  const [me, list, facets] = await Promise.all([
    apiFetch<Me>("/me"),
    apiFetch<JobList>(`/jobs?${api}`),
    apiFetch<JobFacets>("/jobs/facets"),
  ]);
  const pages = Math.max(1, Math.ceil(list.total / PAGE));

  const select = (name: string, label: string, all: string, values: { value: string; count: number }[]) => (
    <select
      name={name}
      aria-label={label}
      defaultValue={params[name as keyof Params] ?? ""}
      className="h-10 rounded-md border border-border bg-background px-2"
    >
      <option value="">{all}</option>
      {values.map((v) => (
        <option key={v.value} value={v.value}>{`${v.value} (${v.count})`}</option>
      ))}
    </select>
  );

  return (
    <div className="flex min-h-screen flex-col">
      <AppHeader email={me.email} active="jobs" />
      <main className="mx-auto w-full max-w-5xl flex-1 space-y-4 p-4">
        <form method="get" className="flex flex-wrap items-end gap-2 text-sm" role="search">
          <Input name="q" aria-label="Search jobs" placeholder="Company or title" defaultValue={params.q ?? ""} className="w-56" />
          <Input name="location" aria-label="Location" placeholder="Location" defaultValue={params.location ?? ""} className="w-40" />
          {select("ats", "ATS", "All ATS", facets.ats)}
          {select("term", "Terms", "All terms", facets.terms)}
          {select("category", "Categories", "All categories", facets.categories)}
          <Button type="submit">Search</Button>
          <Link href="/jobs" className="text-muted-foreground underline">Reset</Link>
        </form>

        <p className="text-sm text-muted-foreground" data-testid="jobs-total">
          {list.total.toLocaleString()} open roles
        </p>

        <ul className="divide-y divide-border rounded-lg border border-border">
          {list.items.map((job) => (
            <li key={job.id} data-testid="job-row" className="flex flex-wrap items-center justify-between gap-3 p-3">
              <div className="min-w-0 flex-1">
                <div className="font-medium">
                  {job.company} <span className="font-normal text-muted-foreground">· {job.title}</span>
                </div>
                <div className="mt-0.5 flex flex-wrap gap-2 text-xs text-muted-foreground">
                  <span>{job.locations.slice(0, 2).join(" · ") || "Location not listed"}</span>
                  {job.terms.length > 0 && <span>{job.terms.join(", ")}</span>}
                  <span className="rounded border border-border px-1">{job.ats}</span>
                  {job.date_posted && <span>{new Date(job.date_posted).toLocaleDateString()}</span>}
                </div>
              </div>
              <div className="flex items-center gap-3 text-sm">
                <a href={job.url} target="_blank" rel="noopener noreferrer" className="underline">
                  Posting
                </a>
                {job.on_board ? (
                  <span className="text-muted-foreground">On your board</span>
                ) : (
                  <form action={addToBoard}>
                    <input type="hidden" name="job_id" value={job.id} />
                    <Button size="sm" variant="outline" type="submit">
                      Add to Inbox
                    </Button>
                  </form>
                )}
              </div>
            </li>
          ))}
          {list.items.length === 0 && <li className="p-6 text-center text-sm text-muted-foreground">No matching roles.</li>}
        </ul>

        <nav className="flex items-center justify-between text-sm" aria-label="Pagination">
          {page > 1 ? <Link className="underline" href={`/jobs?${query(params, { page: String(page - 1) })}`}>← Previous</Link> : <span />}
          <span className="text-muted-foreground">Page {page} of {pages}</span>
          {page < pages ? <Link className="underline" href={`/jobs?${query(params, { page: String(page + 1) })}`}>Next →</Link> : <span />}
        </nav>
      </main>
    </div>
  );
}
