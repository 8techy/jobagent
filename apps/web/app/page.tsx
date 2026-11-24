import type { Me } from "@jobagent/shared";
import { signOut } from "@/auth";
import { KanbanBoard } from "@/components/kanban-board";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  const me = await apiFetch<Me>("/me");

  async function doSignOut() {
    "use server";
    await signOut({ redirectTo: "/login" });
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between border-b border-border px-4 py-3">
        <span className="text-lg font-semibold">jobagent</span>
        <div className="flex items-center gap-3 text-sm">
          <span data-testid="user-email" className="text-muted-foreground">
            {me.email}
          </span>
          <form action={doSignOut}>
            <Button variant="outline" size="sm" type="submit">
              Sign out
            </Button>
          </form>
        </div>
      </header>
      <main className="flex-1 overflow-x-auto p-4">
        <KanbanBoard cards={[]} />
      </main>
    </div>
  );
}
