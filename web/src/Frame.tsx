import { MessageCircle } from "lucide-react";
import { useEffect, useEffectEvent, useRef, type ReactNode } from "react";
import { flushSync } from "react-dom";

import type { Field } from "./api";
import { ChatBox } from "./ChatBox";
import {
  ALL_SEARCHES,
  closeChat,
  HAS_COLUMN,
  isSame,
  keyOf,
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
import { Sidebar, type SidebarProps } from "./Sidebar";
import { useEscapeInside, useShortcuts } from "./shortcuts";
import { texts } from "./texts";
import { useSpokenAnswers, useTalks, useTopic, type Talk } from "./talks";

interface Props extends Omit<SidebarProps, "chosen"> {
  /** What the page shows. Without a search there is nothing to ask about. */
  page: PageSubject | undefined;
  fields: Field[];
  onModel: () => void;
  onOpenHome: (search: number, home: number, part?: string) => void;
  onShowHomes: (search: number, homes: number[]) => void;
  /** What stays in sight below the page. */
  below: ReactNode;
  /** The page. */
  children: ReactNode;
}

const NOTHING: PageSubject = { search: 0, home: null };

/** What stands around every page: the sidebar, and the box of the conversation that is open. */
export function Frame(props: Props) {
  const { page, searches, fields, onModel, onOpenHome, onShowHomes, below, children, ...sidebar } = props;
  const chats = useChats();
  const talks = useTalks(chats, searches);
  const topic = useTopic(page ?? NOTHING, searches);
  const spoken = useSpokenAnswers(talks);
  const box = useRef<HTMLElement>(null);
  const askButton = useRef<HTMLButtonElement>(null);
  /** What had the focus before the box. */
  const origin = useRef<Element | null>(null);
  const open = talks.find(({ isOpen }) => isOpen);
  useFollowing(page, open);
  useEffect(() => {
    // It only came along with the page, so it does not stay.
    for (const { isOpen, isLoaded, last, draft, subject } of talks)
      if (!isOpen && isLoaded && !last && !draft) closeChat(subject);
  });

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
  useShortcuts(page ? { a: askAboutPage } : {});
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
    const search = chosen ?? page?.search ?? 0;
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
      <Sidebar
        {...sidebar}
        searches={searches}
        chosen={page?.search}
        talks={talks}
        onTalk={press}
        onAskAll={() => {
          openBox(ALL_SEARCHES);
        }}
      />
      {children}
      <footer className="page-foot">
        {below}
        {open && (
          <ChatBox
            key={open.key}
            ref={box}
            talk={open}
            page={topic}
            isPageSubject={!page || isSame(open.current, topic.current)}
            isColumn={chats.isColumn}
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
        {page && (
          <button
            className="primary ask"
            ref={askButton}
            title={texts().home.chat.askTitle(topic.name)}
            onClick={askAboutPage}
          >
            <MessageCircle /> {texts().home.chat.askWord}{" "}
            <span className="ask-about">
              {page.home === null ? texts().home.chat.aboutHomes : texts().home.chat.aboutHome}
            </span>
          </button>
        )}
        <div className="visually-hidden" aria-live="polite" ref={spoken} />
      </footer>
    </>
  );
}

/** A column stands beside the page, so its conversation changes with the page. One about all searches stays. */
function useFollowing(page: Subject | undefined, open: Talk | undefined) {
  const { isColumn } = useChats();
  const key = page && keyOf(page);
  const follow = useEffectEvent(() => {
    if (page && open && open.subject.search !== null && isColumn && window.matchMedia(HAS_COLUMN).matches)
      openChat(page);
  });
  const last = useRef(key);
  useEffect(() => {
    if (last.current === key) return;
    last.current = key;
    follow();
  }, [key]);
}
