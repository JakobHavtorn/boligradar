import { useMemo, useRef, useState, type ReactNode } from "react";

import { useCatalogue, type Search, type StoredSearch } from "./api";
import { HomePage } from "./HomePage";
import { KeyNotice } from "./KeyNotice";
import { moveTo, TOP } from "./place";
import { goTo, useRoute } from "./route";
import { SearchPage } from "./SearchPage";
import { freeName, useSearchChanges, useSearches } from "./searches";
import { ShortcutDialog } from "./ShortcutDialog";
import { useShortcuts } from "./shortcuts";

export function App() {
  const route = useRoute();
  const { data: searches, error: searchesError } = useSearches();
  const { data: catalogue, error: catalogueError } = useCatalogue();
  const changes = useSearchChanges();
  const [place, setPlace] = useState(TOP);
  const [showShortcuts, setShowShortcuts] = useState(false);
  const fields = useMemo(() => new Map(catalogue?.fields.map((field) => [field.key, field])), [catalogue]);

  const chosen = route.view === "start" ? searches?.[0] : searches?.find((one) => one.id === route.search);
  const openSearch = (one: StoredSearch) => {
    setPlace(TOP);
    goTo({ view: "list", search: one.id });
  };
  const addAndEdit = async (search: Search | Pick<Search, "name">) => {
    const made = await changes.add({ ...search, name: freeName(search.name, searches ?? []) });
    goTo({ view: "edit", search: made.id });
  };
  useShortcuts({
    "?": () => {
      setShowShortcuts(true);
    },
    ...Object.fromEntries(
      (searches ?? []).slice(0, 9).map((one, index) => [
        String(index + 1),
        () => {
          openSearch(one);
        },
      ]),
    ),
  });

  const error = searchesError ?? catalogueError ?? changes.error;
  const start = (
    <Start
      onNew={() => void addAndEdit({ name: "New search" })}
      onImport={(search) => void addAndEdit(search)}
    />
  );
  return (
    <>
      <header>
        <strong>Boligradar</strong>
        {searches && searches.length > 0 && (
          <nav aria-label="Searches">
            {searches.map((one) => (
              <button
                key={one.id}
                aria-current={one.id === chosen?.id}
                onClick={() => {
                  openSearch(one);
                }}
              >
                {one.search.name}
              </button>
            ))}
            {start}
          </nav>
        )}
        <button
          className="link last"
          onClick={() => {
            setShowShortcuts(true);
          }}
        >
          Keyboard
        </button>
      </header>
      <KeyNotice />
      {error && <Alert>{error.message}</Alert>}
      {searches?.length === 0 && (
        <main>
          <h1>Make your first search</h1>
          <p>A search holds the regions, the budget and what a home must have.</p>
          <div className="row">{start}</div>
        </main>
      )}
      {searches && searches.length > 0 && !chosen && <Alert>There is no such search.</Alert>}
      {chosen && catalogue && route.view === "home" && (
        <HomePage
          key={`${chosen.id}/${route.home}`}
          search={chosen}
          id={route.home}
          fields={fields}
          place={place}
          onBack={() => {
            setPlace({ ...place, home: route.home });
            goTo({ view: "list", search: chosen.id });
          }}
          onMove={(home, index) => {
            setPlace(moveTo(place, home, index));
            goTo({ view: "home", search: chosen.id, home }, { replaces: true });
          }}
        />
      )}
      {chosen && catalogue && route.view !== "home" && (
        <SearchPage
          key={chosen.id}
          id={chosen.id}
          search={chosen.search}
          fields={fields}
          catalogue={catalogue}
          isEditing={route.view === "edit"}
          place={place}
          onPlace={setPlace}
          onChange={(search) => {
            changes.change(chosen.id, search);
          }}
          onEdit={(isEditing) => {
            goTo({ view: isEditing ? "edit" : "list", search: chosen.id });
          }}
          onCopy={() => void addAndEdit({ ...chosen.search, name: `${chosen.search.name}, copy` })}
          onDelete={() => {
            if (!window.confirm(`Delete the search "${chosen.search.name}"?`)) return;
            void changes.remove(chosen.id).then(() => {
              goTo({ view: "start" });
            });
          }}
          onOpen={(home) => {
            setPlace({ ...place, home });
            goTo({ view: "home", search: chosen.id, home });
          }}
        />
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

const Alert = ({ children }: { children: ReactNode }) => (
  <p role="alert" className="alert">
    {children}
  </p>
);

/** The two ways to begin a search: an empty one, or one from a file. */
function Start({ onNew, onImport }: { onNew: () => void; onImport: (search: Search) => void }) {
  const file = useRef<HTMLInputElement>(null);
  const [problem, setProblem] = useState("");
  const read = async (chosen: File) => {
    try {
      onImport(JSON.parse(await chosen.text()) as Search);
      setProblem("");
    } catch {
      setProblem(`${chosen.name} is not a search from Boligradar.`);
    }
  };
  return (
    <>
      <button onClick={onNew}>New search</button>
      <button onClick={() => file.current?.click()}>Import</button>
      <input
        ref={file}
        type="file"
        accept="application/json,.json"
        hidden
        aria-label="File with a search"
        onChange={(event) => {
          const chosen = event.target.files?.[0];
          if (chosen) void read(chosen);
          event.target.value = "";
        }}
      />
      {problem && <span role="alert">{problem}</span>}
    </>
  );
}
