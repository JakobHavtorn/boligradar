import { useState } from "react";

import { useHomes } from "./api";
import { HomePage } from "./HomePage";
import { HomeTable } from "./HomeTable";
import { goTo, useRoute } from "./route";
import { ShortcutDialog } from "./ShortcutDialog";
import { useShortcuts } from "./shortcuts";

export function App() {
  const route = useRoute();
  const [lastOpened, setLastOpened] = useState<number | null>(null);
  const [showShortcuts, setShowShortcuts] = useState(false);
  useShortcuts({
    "?": () => {
      setShowShortcuts(true);
    },
  });

  const open = (id: number) => {
    setLastOpened(id);
    goTo({ view: "home", id });
  };
  return (
    <>
      <header>
        <strong>Boligradar</strong>
        <button
          className="link"
          onClick={() => {
            setShowShortcuts(true);
          }}
        >
          Keyboard
        </button>
      </header>
      {route.view === "home" ? (
        <HomePage
          key={route.id}
          id={route.id}
          onBack={() => {
            goTo({ view: "list" });
          }}
        />
      ) : (
        <ListPage startAt={lastOpened} onOpen={open} />
      )}
      {showShortcuts && (
        <ShortcutDialog
          onClose={() => {
            setShowShortcuts(false);
          }}
        />
      )}
    </>
  );
}

function ListPage({ startAt, onOpen }: { startAt: number | null; onOpen: (id: number) => void }) {
  const { data: homes, error } = useHomes();
  return (
    <main>
      {error && <p role="alert">Cannot load the homes. {error.message}</p>}
      {homes && <h1>{homes.length} homes</h1>}
      {homes?.length === 0 && <p>There are no homes yet.</p>}
      {homes && homes.length > 0 && <HomeTable homes={homes} startAt={startAt} onOpen={onOpen} />}
    </main>
  );
}
