import { Minus, PanelRight, PictureInPicture2, X } from "lucide-react";
import type { ReactNode, Ref } from "react";

import { setColumn } from "./chats";
import { Edge } from "./Edge";
import type { Talk, Topic } from "./talks";

interface Props {
  ref: Ref<HTMLElement>;
  talk: Talk;
  /** What the page shows. */
  page: Topic;
  isPageSubject: boolean;
  isColumn: boolean;
  onAskAboutPage: () => void;
  onSmall: () => void;
  onClose: () => void;
  children: ReactNode;
}

/** One conversation, as a box on the page or as a column beside it. It is a part of the page, so the page stays in use beside it. */
export function ChatBox(props: Props) {
  const { ref, talk, page, isPageSubject, isColumn, onAskAboutPage, onSmall, onClose, children } = props;
  return (
    <section
      className={isColumn ? "chat column" : "chat"}
      id="chat"
      aria-labelledby="chat-title"
      ref={ref}
      tabIndex={-1}
    >
      <Edge
        key={String(isColumn)}
        {...(isColumn
          ? { name: "column", normal: 420, most: 900 }
          : { name: "chat", normal: 380, most: 760 })}
        label="Width of the conversation"
        of="chat"
        side="left"
        least={320}
      />
      <div className="chat-head">
        <div>
          <h2 id="chat-title">{talk.name}</h2>
          <small>{talk.detail}</small>
        </div>
        <Control label="Make small" title="Make small (Esc)" icon={<Minus />} onPress={onSmall} />
        <Control
          label={isColumn ? "Show as a box" : "Show as a column"}
          className="to-column"
          icon={isColumn ? <PictureInPicture2 /> : <PanelRight />}
          onPress={() => {
            setColumn(!isColumn);
          }}
        />
        <Control
          label="Close this conversation"
          title="Close. The questions and answers stay stored"
          icon={<X />}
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
  icon: ReactNode;
  className?: string;
  onPress: () => void;
}

const Control = ({ label, title = label, icon, className, onPress }: ControlProps) => (
  <button className={`chat-control ${className ?? ""}`} aria-label={label} title={title} onClick={onPress}>
    {icon}
  </button>
);
