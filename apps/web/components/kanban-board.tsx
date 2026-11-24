// Board shell. Drag-and-drop (dnd-kit) and real cards arrive in M1.

export const COLUMNS = [
  { id: "inbox", title: "Inbox" },
  { id: "prepare", title: "Prepare" },
  { id: "needs_you", title: "Needs you" },
  { id: "ready_to_submit", title: "Ready to submit" },
  { id: "applied", title: "Applied" },
  { id: "interview", title: "Interview" },
  { id: "closed", title: "Closed" },
] as const;

export type ColumnId = (typeof COLUMNS)[number]["id"];

export interface BoardCard {
  id: string;
  column: ColumnId;
  company: string;
  title: string;
}

export function KanbanBoard({ cards }: { cards: BoardCard[] }) {
  return (
    <div className="flex min-w-max gap-3">
      {COLUMNS.map((col) => {
        const colCards = cards.filter((c) => c.column === col.id);
        return (
          <section
            key={col.id}
            data-testid="kanban-column"
            aria-label={col.title}
            className="flex w-64 shrink-0 flex-col rounded-lg bg-muted p-3"
          >
            <h2 className="mb-2 flex items-center justify-between text-sm font-medium">
              {col.title}
              <span className="text-muted-foreground">{colCards.length}</span>
            </h2>
            {colCards.length === 0 ? (
              <p className="py-6 text-center text-xs text-muted-foreground">Nothing here yet</p>
            ) : (
              colCards.map((c) => (
                <article
                  key={c.id}
                  data-testid="kanban-card"
                  className="mb-2 rounded-md border border-border bg-background p-2 text-sm"
                >
                  <div className="font-medium">{c.company}</div>
                  <div className="text-muted-foreground">{c.title}</div>
                </article>
              ))
            )}
          </section>
        );
      })}
    </div>
  );
}
