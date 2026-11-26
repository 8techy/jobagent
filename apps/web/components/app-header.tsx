import Link from "next/link";
import { signOut } from "@/auth";
import { Button } from "@/components/ui/button";

export function AppHeader({ email, active }: { email: string; active: "board" | "jobs" }) {
  async function doSignOut() {
    "use server";
    await signOut({ redirectTo: "/login" });
  }

  const tab = (href: string, label: string, key: "board" | "jobs") => (
    <Link
      href={href}
      aria-current={active === key ? "page" : undefined}
      className={
        active === key
          ? "rounded-md bg-muted px-3 py-1.5 font-medium"
          : "rounded-md px-3 py-1.5 text-muted-foreground hover:bg-muted"
      }
    >
      {label}
    </Link>
  );

  return (
    <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
      <div className="flex items-center gap-4">
        <span className="text-lg font-semibold">jobagent</span>
        <nav className="flex gap-1 text-sm">
          {tab("/", "Board", "board")}
          {tab("/jobs", "Find jobs", "jobs")}
        </nav>
      </div>
      <div className="flex items-center gap-3 text-sm">
        <span data-testid="user-email" className="text-muted-foreground">
          {email}
        </span>
        <form action={doSignOut}>
          <Button variant="outline" size="sm" type="submit">
            Sign out
          </Button>
        </form>
      </div>
    </header>
  );
}
