import type { ReactNode, Ref } from "react";

import { setLarge } from "./chats";
import type { Talk, Topic } from "./talks";

interface Props {
  ref: Ref<HTMLElement>;
  talk: Talk;
  /** What the page shows. */
  page: Topic;
  isPageSubject: boolean;
  isLarge: boolean;
  onAskAboutPage: () => void;
  onSmall: () => void;
  onClose: () => void;
  children: ReactNode;
}

/** One conversation above the bar. It is a part of the page, so the page stays in use beside it. */
export function ChatBox(props: Props) {
  const { ref, talk, page, isPageSubject, isLarge, onAskAboutPage, onSmall, onClose, children } = props;
  return (
    <section className={isLarge ? "chat large" : "chat"} aria-labelledby="chat-title" ref={ref} tabIndex={-1}>
      <div className="chat-head">
        <div>
          <h2 id="chat-title">{talk.name}</h2>
          <small>{talk.detail}</small>
        </div>
        <Control label="Make small" title="Make small (Esc)" path="M2 10h8" onPress={onSmall} />
        <Control
          label={isLarge ? "Make normal" : "Make large"}
          path={isLarge ? "M4.5 1.5v3h-3M7.5 10.5v-3h3" : "M7.5 1.5h3v3M4.5 10.5h-3v-3"}
          onPress={() => {
            setLarge(!isLarge);
          }}
        />
        <Control
          label="Close this conversation"
          title="Close. The questions and answers stay stored"
          path="M2 2l8 8M10 2l-8 8"
          onPress={onClose}
        />
      </div>
      {!isPageSubject && (
        <p className="chat-elsewhere" role="status">
          The page shows {page.name}.{" "}
          <button className="link" onClick={onAskAboutPage}>
            Ask about {page.name}
          </button>
        </p>
      )}
      {children}
    </section>
  );
}

interface ControlProps {
  label: string;
  title?: string;
  path: string;
  onPress: () => void;
}

const Control = ({ label, title = label, path, onPress }: ControlProps) => (
  <button className="chat-control" aria-label={label} title={title} onClick={onPress}>
    <svg viewBox="0 0 12 12" aria-hidden="true">
      <path d={path} />
    </svg>
  </button>
);
