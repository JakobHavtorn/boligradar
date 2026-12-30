import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { useCatalogue, type Search, type StoredSearch } from "./api";
import { BackupNotice, BackupTime } from "./BackupNotice";
import { fieldsFor } from "./fields";
import { HomePage } from "./HomePage";
import { ActivityDialog } from "./ActivityDialog";
import { BottomBar } from "./BottomBar";
import { closeChatsOf } from "./chats";
import { useCollectWhenDue } from "./collection";
import { KeyNotice } from "./KeyNotice";
import { KeysDialog } from "./KeysDialog";
import { ReportsDialog } from "./ReportsDialog";
import { WindowBack } from "./WindowBack";
import { useWaitingReports } from "./reports";
import { LabelPage } from "./LabelPage";
import { HomesPage } from "./HomesPage";
import { ModelDialog } from "./ModelDialog";
import { showPart } from "./PageContents";
import { PickBar } from "./PickControls";
import { moveTo, TOP } from "./place";
import { storePicks, usePicks } from "./picks";
import { goTo, useRoute, type Route } from "./route";
import { SearchPage } from "./SearchPage";
import { freeName, useSearchChanges, useSearches } from "./searches";
import { ShortcutDialog } from "./ShortcutDialog";
import { useShortcuts } from "./shortcuts";
import { storeView } from "./view";

export function App() {
  const route = useRoute();
  const { data: searches, error: searchesError } = useSearches();
  const { data: catalogue, error: catalogueError } = useCatalogue();
  const changes = useSearchChanges();
  useCollectWhenDue();
  const [place, setPlace] = useState(TOP);
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [showModel, setShowModel] = useState(false);
  const [showKeys, setShowKeys] = useState(false);
  const [showReports, setShowReports] = useState(false);
  const waitingReports = useWaitingReports().data?.files.length ?? 0;
  const [showActivity, setShowActivity] = useState(false);
  const chosen = route.view === "start" ? searches?.[0] : searches?.find((one) => one.id === route.search);
  const chosenId = chosen?.id ?? 0;
  const fields = useMemo(() => fieldsFor(catalogue?.fields ?? [], chosen?.search), [catalogue, chosen]);
  const picks = usePicks(chosenId);
  // The address holds the homes beside each other. So a bookmark also decides what is picked.
  useEffect(() => {
    if (route.view === "homes") storePicks(route.search, route.homes);
  }, [route]);
  // Where the user was before the editor, a home or the picked homes. They come back to it.
  const [origin, setOrigin] = useState<Route | null>(null);
  const goFurther = (to: Route, part?: string) => {
    if (route.view === "list" || route.view === "groups" || route.view === "homes") setOrigin(route);
    goTo(to, { part });
  };
  const goBack = () => {
    const isUsable = origin && origin.view !== route.view && "search" in origin && origin.search === chosenId;
    goTo(isUsable ? origin : { view: "list", search: chosenId });
  };
  const compare = () => {
    if (chosen && picks.homes.length > 1) goFurther({ view: "homes", search: chosen.id, homes: picks.homes });
  };
  const openHome = (home: number) => {
    goFurther({ view: "home", search: chosenId, home });
  };
  /** Also for a home of another search. When the page shows it already, only the part comes into view. */
  const openPart = (search: number, home: number, part?: string) => {
    if (part && route.view === "home" && route.search === search && route.home === home) showPart(part);
    else goFurther({ view: "home", search, home }, part);
  };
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
    ...(route.view !== "homes" && { v: compare }),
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
        <WindowBack />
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
          </nav>
        )}
        {searches && searches.length > 0 && <div className="row start">{start}</div>}
        <BackupTime />
        <button
          className="link"
          onClick={() => {
            setShowModel(true);
          }}
        >
          Model
        </button>
        <button
          className="link"
          onClick={() => {
            setShowKeys(true);
          }}
        >
          Keys
        </button>
        <button
          className="link"
          onClick={() => {
            setShowReports(true);
          }}
        >
          {waitingReports > 0 ? `Reports (${waitingReports} new)` : "Reports"}
        </button>
        <button
          className="link"
          onClick={() => {
            setShowShortcuts(true);
          }}
        >
          Keyboard
        </button>
      </header>
      <KeyNotice
        onOpen={() => {
          setShowKeys(true);
        }}
      />
      <BackupNotice />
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
          picks={picks}
          onBack={() => {
            setPlace({ ...place, home: route.home });
            goBack();
          }}
          onOpen={openHome}
          onLabel={() => {
            goFurther({ view: "label", search: chosen.id, home: route.home });
          }}
          onMove={(home, index) => {
            setPlace(moveTo(place, home, index));
            goTo({ view: "home", search: chosen.id, home }, { replaces: true });
          }}
        />
      )}
      {chosen && route.view === "label" && (
        <LabelPage
          home={route.home}
          onBack={() => {
            goTo({ view: "home", search: chosen.id, home: route.home });
          }}
          onNext={(home) => {
            goTo({ view: "label", search: chosen.id, home }, { replaces: true });
          }}
        />
      )}
      {chosen && catalogue && route.view === "homes" && (
        <HomesPage
          search={chosen}
          ids={route.homes}
          fields={fields}
          onChange={(homes) => {
            storePicks(chosen.id, homes);
            if (homes.length > 0) goTo({ ...route, homes }, { replaces: true });
            else goBack();
          }}
          onBack={goBack}
          onOpen={openHome}
        />
      )}
      {chosen && catalogue && route.view !== "home" && route.view !== "label" && route.view !== "homes" && (
        <SearchPage
          key={chosen.id}
          id={chosen.id}
          search={chosen.search}
          fields={fields}
          catalogue={catalogue}
          route={route.view === "start" ? { view: "list", search: chosen.id } : route}
          picks={picks}
          place={place}
          onPlace={setPlace}
          onChange={(search) => {
            changes.change(chosen.id, search);
          }}
          onEdit={(isEditing) => {
            if (isEditing) goFurther({ view: "edit", search: chosen.id });
            else goBack();
          }}
          onCopy={() => void addAndEdit({ ...chosen.search, name: `${chosen.search.name}, copy` })}
          onDelete={() => {
            if (!window.confirm(`Delete the search "${chosen.search.name}"?`)) return;
            void changes.remove(chosen.id).then(() => {
              storePicks(chosen.id, []);
              closeChatsOf(chosen.id);
              goTo({ view: "start" });
            });
          }}
          onOpen={(home) => {
            setPlace({ ...place, home });
            openHome(home);
          }}
        />
      )}
      <BottomBar
        page={
          chosen && {
            search: chosen.id,
            home: route.view === "home" || route.view === "label" ? route.home : null,
          }
        }
        searches={searches ?? []}
        fields={catalogue?.fields ?? []}
        onActivity={() => {
          setShowActivity(true);
        }}
        onModel={() => {
          setShowModel(true);
        }}
        onOpenHome={openPart}
        onShowHomes={(search, homes) => {
          setPlace(TOP);
          storeView("map");
          goTo({ view: "list", search, homes });
        }}
      >
        {chosen && route.view !== "edit" && route.view !== "label" && route.view !== "homes" && (
          <PickBar picks={picks} onCompare={compare} />
        )}
      </BottomBar>
      {showModel && (
        <ModelDialog
          onClose={() => {
            setShowModel(false);
          }}
        />
      )}
      {showActivity && (
        <ActivityDialog
          municipalities={catalogue?.municipalities ?? {}}
          onOpen={
            chosen &&
            ((home) => {
              setShowActivity(false);
              openHome(home);
            })
          }
          onClose={() => {
            setShowActivity(false);
          }}
        />
      )}
      {showKeys && (
        <KeysDialog
          onClose={() => {
            setShowKeys(false);
          }}
        />
      )}
      {showReports && (
        <ReportsDialog
          onClose={() => {
            setShowReports(false);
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
