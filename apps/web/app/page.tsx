import type { Board, Me } from "@jobagent/shared";
import { AppHeader } from "@/components/app-header";
import { BoardView } from "@/components/board-view";
import { PasteUrlForm } from "@/components/paste-url-form";
import { apiFetch } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function BoardPage() {
  const [me, board] = await Promise.all([apiFetch<Me>("/me"), apiFetch<Board>("/board")]);

  return (
    <div className="flex min-h-screen flex-col">
      <AppHeader email={me.email} active="board" />
      <main className="flex-1 space-y-4 p-4">
        <PasteUrlForm />
        <BoardView initialCards={board.cards} />
      </main>
    </div>
  );
}
