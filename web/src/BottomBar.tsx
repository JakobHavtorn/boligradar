import { useRef, type ReactNode } from "react";
import { flushSync } from "react-dom";

import { ActivityButton } from "./ActivityButton";
import type { Field, StoredSearch } from "./api";
import { ChatBox } from "./ChatBox";
import { ChatPlaces } from "./ChatPlaces";
import {
  ALL_SEARCHES,
  closeChat,
  isSame,
  makeSmall,
  openChat,
  useChats,
  type PageSubject,
  type Subject,
} from "./chats";
import { fieldsFor } from "./fields";
import { HomeConversation } from "./HomeConversation";
import type { OpenHome } from "./HomeLink";
import { AllSearchesConversation, SearchConversation } from "./SearchConversation";
import { useEscapeInside, useShortcuts } from "./shortcuts";
import { useSpokenAnswers, useTalks, useTopic, type Talk } from "./talks";

interface Props {
  /** What the page shows. Without a search there is nothing to ask about. */
  page: PageSubject | undefined;
  searches: StoredSearch[];
  fields: Field[];
  onActivity: () => void;
  onModel: () => void;
  onOpenHome: (search: number, home: number, part?: string) => void;
  onShowHomes: (search: number, homes: number[]) => void;
  /** What stands above the bar, on the same page. */
  children: ReactNode;
}

/** The bar at the bottom of every page: what the tool does now, and the conversations with the model. */
export function BottomBar({ page, onActivity, children, ...rest }: Props) {
  return (
    <footer className="bottom">
      {children}
      <div className="bar">
        <ActivityButton onOpen={onActivity} />
        {page && <Conversations page={page} {...rest} />}
      </div>
    </footer>
  );
}

type ConversationsProps = Pick<Props, "searches" | "fields" | "onModel" | "onOpenHome" | "onShowHomes"> & {
  page: PageSubject;
};

/** The places of the conversations, the button to ask about the page, and the box of the one that is open. */
function Conversations({ page, searches, fields, onModel, onOpenHome, onShowHomes }: ConversationsProps) {
  const chats = useChats();
  const talks = useTalks(chats, searches);
  const topic = useTopic(page, searches);
  const spoken = useSpokenAnswers(talks);
  const box = useRef<HTMLElement>(null);
  const askButton = useRef<HTMLButtonElement>(null);
  /** What had the focus before the box. */
  const origin = useRef<Element | null>(null);
  const open = talks.find(({ isOpen }) => isOpen);

  const openBox = (subject: Subject) => {
    if (!box.current?.contains(document.activeElement)) origin.current = document.activeElement;
    flushSync(() => {
      openChat(subject);
    });
    const next = box.current?.querySelector<HTMLElement>("textarea:enabled, .model-off button");
    (next ?? box.current)?.focus();
  };
  /** Runs what takes the box away. A focus inside it goes back to where it was, and the page does not scroll. */
  const leaveBox = (action: () => void) => {
    const hadFocus = box.current?.contains(document.activeElement);
    flushSync(action);
    if (!hadFocus) return;
    const isThere = origin.current instanceof HTMLElement && origin.current.isConnected;
    const next = isThere ? (origin.current as HTMLElement) : askButton.current;
    next?.focus({ preventScroll: true });
  };
  const askAboutPage = () => {
    openBox(talks.find(({ current }) => isSame(current, topic.current))?.subject ?? topic.current);
  };
  const press = (talk: Talk) => {
    if (talk.isOpen) leaveBox(makeSmall);
    else openBox(talk.subject);
  };
  useShortcuts({ a: askAboutPage });
  useEscapeInside(box, () => {
    leaveBox(makeSmall);
  });

  /** A box that fills the window would hide what the user just opened. */
  const uncoverPage = () => {
    const width = box.current?.getBoundingClientRect().width ?? 0;
    if (width > 0 && width >= document.documentElement.clientWidth) leaveBox(makeSmall);
  };
  const conversationOf = ({ subject: { search: chosen, home }, name }: Talk) => {
    // A conversation about all searches opens each home in the search that the model looked in.
    const search = chosen ?? page.search;
    const openHome: OpenHome = (id, part, inSearch = search) => {
      onOpenHome(inSearch, id, part);
      uncoverPage();
    };
    if (chosen === null) {
      return (
        <AllSearchesConversation
          search={search}
          fields={fieldsFor(fields, undefined)}
          onModel={onModel}
          onOpen={openHome}
        />
      );
    }
    const shared = { search, name, onModel, onOpen: openHome };
    const own = searches.find(({ id }) => id === search)?.search;
    const known = { ...shared, fields: fieldsFor(fields, own) };
    if (home !== null) return <HomeConversation {...known} home={home} />;
    return (
      <SearchConversation
        {...known}
        onShowHomes={(homes) => {
          onShowHomes(search, homes);
          uncoverPage();
        }}
      />
    );
  };
  return (
    <>
      {open && (
        <ChatBox
          key={open.key}
          ref={box}
          talk={open}
          page={topic}
          isPageSubject={isSame(open.current, topic.current)}
          isLarge={chats.isLarge}
          onAskAboutPage={askAboutPage}
          onSmall={() => {
            leaveBox(makeSmall);
          }}
          onClose={() => {
            leaveBox(() => {
              closeChat(open.subject);
            });
          }}
        >
          {conversationOf(open)}
        </ChatBox>
      )}
      <ChatPlaces talks={talks} search={page.search} onPress={press} />
      <button
        className="primary"
        ref={askButton}
        title={`Ask about ${topic.name} (a)`}
        onClick={askAboutPage}
      >
        Ask <span className="ask-about">about {page.home === null ? "these homes" : "this home"}</span>
      </button>
      {searches.length > 1 && (
        <button
          title="Ask about the homes of all searches"
          onClick={() => {
            openBox(ALL_SEARCHES);
          }}
        >
          All searches
        </button>
      )}
      <div className="visually-hidden" aria-live="polite" ref={spoken} />
    </>
  );
}
