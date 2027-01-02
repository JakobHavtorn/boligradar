import { Minus, PanelRight, PictureInPicture2, X } from "lucide-react";
import type { ReactNode, Ref } from "react";

import { setColumn } from "./chats";
import { Edge } from "./Edge";
import { texts } from "./texts";
import type { Talk, Topic } from "./talks";

interface Props {
  ref: Ref<HTMLElement>;
  talk: Talk;
  /** The page shows. */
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
  const words = texts().home.chat;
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
        label={words.width}
        of="chat"
        side="left"
        least={320}
      />
      <div className="chat-head">
        <div>
          <h2 id="chat-title">{talk.name}</h2>
          <small>{talk.detail}</small>
        </div>
        <Control label={words.makeSmall} title={words.makeSmallKey} icon={<Minus />} onPress={onSmall} />
        <Control
          label={isColumn ? words.showAsBox : words.showAsColumn}
          className="to-column"
          icon={isColumn ? <PictureInPicture2 /> : <PanelRight />}
          onPress={() => {
            setColumn(!isColumn);
          }}
        />
        <Control label={words.closeConversation} title={words.closeTitle} icon={<X />} onPress={onClose} />
      </div>
      {!isPageSubject && (
        <p className="chat-elsewhere" role="status">
          {words.thePageShows(page.name)}
          <button className="link" onClick={onAskAboutPage}>
            {words.askAbout(page.name)}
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
