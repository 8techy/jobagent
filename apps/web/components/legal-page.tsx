export function LegalPage({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <main className="mx-auto max-w-2xl space-y-4 p-6 text-sm leading-6">
      <div role="note" className="rounded-md bg-warning p-3 text-warning-foreground">
        <strong>Template only.</strong> Operators must review and adapt this page with legal
        counsel before using it with real users or submitting it for carrier review.
      </div>
      <h1 className="text-2xl font-semibold">{title}</h1>
      {children}
    </main>
  );
}
