import { Layers, MessageCircle } from "lucide-react";

import { SidebarItem } from "./SidebarItem";
import type { Talk } from "./talks";
import { texts } from "./texts";

interface Props {
  talks: Talk[];
  /** The search of the page. A conversation of another one says so. */
  search: number | undefined;
  onPress: (talk: Talk) => void;
  /** Begins the conversation about all searches. It has a place before the first question. */
  onAskAll?: () => void;
}

/** The conversations, with a sign when the model answers or a new answer waits. */
export function ChatPlaces({ talks, search, onPress, onAskAll }: Props) {
  const canAskAll = onAskAll && !talks.some(({ subject }) => subject.search === null);
  if (talks.length === 0 && !canAskAll) return null;
  const said = texts().sidebar;
  return (
    <div role="group" aria-label={said.conversations}>
      <h2>{said.conversations}</h2>
      {canAskAll && (
        <SidebarItem icon={<Layers />} name={said.allSearches} title={said.askAll} onClick={onAskAll} />
      )}
      {talks.map((talk) => {
        const { detail, state, isOpen, subject } = talk;
        const isElsewhere = subject.search !== search && subject.home !== null;
        const name = isElsewhere ? `${talk.name}, ${detail}` : talk.name;
        return (
          <SidebarItem
            key={talk.key}
            className={state === "new" ? "waits" : undefined}
            icon={state === "quiet" ? <MessageCircle /> : <i className={`talk-sign ${state}`} />}
            name={name}
            label={name + said.signs[state]}
            title={`${talk.name}. ${detail}`}
            isOpen={isOpen}
            onClick={() => {
              onPress(talk);
            }}
          />
        );
      })}
    </div>
  );
}
