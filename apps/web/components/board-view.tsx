"use client";

import {
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type DragEndEvent,
} from "@dnd-kit/core";
import type { BoardCard, BoardStatus, ManualStatus } from "@jobagent/shared";
import { useEffect, useMemo, useState, useTransition } from "react";
import { moveCard } from "@/lib/actions";
import { AWAITING_REASONS, COLUMNS, isManual, STATE_LABELS } from "@/lib/board";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/input";

interface Filters {
  q: string;
  ats: string;
  term: string;
  location: string;
  minScore: string;
}

const EMPTY: Filters = { q: "", ats: "", term: "", location: "", minScore: "" };

function matches(card: BoardCard, f: Filters): boolean {
  const j = card.job;
  const q = f.q.trim().toLowerCase();
  if (q && !`${j.company} ${j.title}`.toLowerCase().includes(q)) return false;
  if (f.ats && j.ats !== f.ats) return false;
  if (f.term && !j.terms.includes(f.term)) return false;
  const loc = f.location.trim().toLowerCase();
  if (loc && !j.locations.join(" | ").toLowerCase().includes(loc)) return false;
  if (f.minScore !== "") {
    const min = Number(f.minScore);
    if (card.score == null || card.score < min) return false;
  }
  return true;
}

export function BoardView({ initialCards }: { initialCards: BoardCard[] }) {
  const [cards, setCards] = useState(initialCards);
  const [filters, setFilters] = useState<Filters>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [, startTransition] = useTransition();

  // A server revalidation (e.g. after paste-a-URL) brings new props.
  useEffect(() => setCards(initialCards), [initialCards]);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor),
  );

  const options = useMemo(
    () => ({
      ats: [...new Set(cards.map((c) => c.job.ats))].sort(),
      terms: [...new Set(cards.flatMap((c) => c.job.terms))].sort(),
    }),
    [cards],
  );
  const visible = cards.filter((c) => matches(c, filters));

  function move(cardId: string, status: ManualStatus) {
    const before = cards;
    const current = cards.find((c) => c.id === cardId);
    if (!current || current.status === status) return;
    setError(null);
    setCards((cs) => cs.map((c) => (c.id === cardId ? { ...c, status } : c)));
    startTransition(async () => {
      const result = await moveCard(cardId, status);
      if (result.ok) {
        setCards((cs) => cs.map((c) => (c.id === cardId ? result.data : c)));
      } else {
        setCards(before);
        setError(result.error);
      }
    });
  }

  function onDragEnd(event: DragEndEvent) {
    const target = event.over?.id as BoardStatus | undefined;
    if (!target || !isManual(target)) return;
    move(String(event.active.id), target);
  }

  const set = (key: keyof Filters) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setFilters((f) => ({ ...f, [key]: e.target.value }));

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end gap-2 text-sm" role="search" aria-label="Filter board">
        <Input aria-label="Search board" placeholder="Search company or title" value={filters.q} onChange={set("q")} className="w-56" />
        <select aria-label="ATS" value={filters.ats} onChange={set("ats")} className="h-10 rounded-md border border-border bg-background px-2">
          <option value="">All ATS</option>
          {options.ats.map((a) => (
            <option key={a} value={a}>{a}</option>
          ))}
        </select>
        <select aria-label="Term" value={filters.term} onChange={set("term")} className="h-10 rounded-md border border-border bg-background px-2">
          <option value="">All terms</option>
          {options.terms.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
        <Input aria-label="Location" placeholder="Location" value={filters.location} onChange={set("location")} className="w-40" />
        <Input aria-label="Minimum score" type="number" min={0} max={100} placeholder="Min score" value={filters.minScore} onChange={set("minScore")} className="w-28" />
        {JSON.stringify(filters) !== JSON.stringify(EMPTY) && (
          <button type="button" className="text-muted-foreground underline" onClick={() => setFilters(EMPTY)}>
            Clear
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="rounded-md bg-warning p-2 text-sm text-warning-foreground">
          {error}
        </p>
      )}
      <DndContext sensors={sensors} onDragEnd={onDragEnd}>
        <div className="overflow-x-auto pb-2">
          <div className="flex min-w-max gap-3">
            {COLUMNS.map((col) => (
              <Column
                key={col.id}
                id={col.id}
                title={col.title}
                droppable={col.manual}
                cards={visible.filter((c) => c.status === col.id)}
                onMove={move}
              />
            ))}
          </div>
        </div>
      </DndContext>
    </div>
  );
}

function Column({
  id,
  title,
  droppable,
  cards,
  onMove,
}: {
  id: BoardStatus;
  title: string;
  droppable: boolean;
  cards: BoardCard[];
  onMove: (id: string, s: ManualStatus) => void;
}) {
  const { setNodeRef, isOver } = useDroppable({ id, disabled: !droppable });
  return (
    <section
      ref={setNodeRef}
      data-testid="kanban-column"
      data-column={id}
      aria-label={title}
      className={cn(
        "flex min-h-40 w-64 shrink-0 flex-col rounded-lg bg-muted p-3 transition-colors",
        isOver && "ring-2 ring-primary",
      )}
    >
      <h2 className="mb-2 flex items-center justify-between text-sm font-medium">
        {title}
        <span className="text-muted-foreground">{cards.length}</span>
      </h2>
      {cards.length === 0 ? (
        <p className="py-6 text-center text-xs text-muted-foreground">Nothing here yet</p>
      ) : (
        cards.map((c) => <Card key={c.id} card={c} onMove={onMove} />)
      )}
    </section>
  );
}

function Card({ card, onMove }: { card: BoardCard; onMove: (id: string, s: ManualStatus) => void }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id: card.id });
  const j = card.job;
  const app = card.application;
  const style = transform ? { transform: `translate3d(${transform.x}px, ${transform.y}px, 0)` } : undefined;

  return (
    <article
      ref={setNodeRef}
      style={style}
      data-testid="kanban-card"
      data-card-id={card.id}
      className={cn(
        "mb-2 cursor-grab touch-none rounded-md border border-border bg-background p-2 text-sm shadow-sm",
        isDragging && "relative z-10 opacity-80 shadow-lg",
      )}
      {...attributes}
      {...listeners}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="truncate font-medium">{j.company}</div>
          <div className="text-muted-foreground">{j.title}</div>
        </div>
        {card.score != null && (
          <span className="shrink-0 rounded bg-muted px-1.5 text-xs font-medium">{Math.round(card.score)}</span>
        )}
      </div>
      <div className="mt-1 flex flex-wrap gap-1 text-xs text-muted-foreground">
        {j.locations[0] && <span>{j.locations[0]}</span>}
        <span className="rounded border border-border px-1">{j.ats}</span>
        {!j.is_active && <span className="rounded bg-warning px-1 text-warning-foreground">posting closed</span>}
      </div>
      {app && app.state !== "cancelled" && (
        <div className="mt-1 text-xs" data-testid="application-state">
          {STATE_LABELS[app.state] ?? app.state}
          {app.awaiting_reason && (
            <div className="text-warning-foreground">{AWAITING_REASONS[app.awaiting_reason] ?? app.awaiting_reason}</div>
          )}
        </div>
      )}
      <div className="mt-2 flex items-center justify-between gap-2 text-xs">
        <a
          href={j.url}
          target="_blank"
          rel="noopener noreferrer"
          className="underline"
          onPointerDown={(e) => e.stopPropagation()}
        >
          View posting
        </a>
        {/* Non-drag alternative (keyboard, screen readers, small screens). */}
        <select
          aria-label={`Move ${j.company} ${j.title}`}
          value=""
          onPointerDown={(e) => e.stopPropagation()}
          onKeyDown={(e) => e.stopPropagation()}
          onChange={(e) => e.target.value && onMove(card.id, e.target.value as ManualStatus)}
          className="rounded border border-border bg-background px-1 py-0.5"
        >
          <option value="">Move to…</option>
          {COLUMNS.filter((c) => c.manual && c.id !== card.status).map((c) => (
            <option key={c.id} value={c.id}>
              {c.title}
            </option>
          ))}
        </select>
      </div>
    </article>
  );
}
