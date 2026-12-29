import { LOOKED_UP_IN_ALL, type AnswerPart, type Exchange } from "./ask";
import { Conversation, Doubts, type ConversationProps } from "./Conversation";
import { sourceName } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { PickButton } from "./PickControls";
import { usePicks } from "./picks";

type Props = Pick<ConversationProps, "name" | "onModel"> & { search: number; onOpen: OpenHome };

/** The questions about all homes of a search. */
export function SearchConversation({ search, name, onModel, onOpen }: Props) {
  return (
    <Conversation
      subject={{ search, home: null }}
      name={name}
      example="Which three have the best garden for children, and why?"
      nameOf={(tool) => LOOKED_UP_IN_ALL[tool] ?? tool}
      showPart={(part) => <PartAboutHomes part={part} search={search} onOpen={onOpen} />}
      showMore={(exchange) => <HomesOfAnswer exchange={exchange} search={search} />}
      onModel={onModel}
    />
  );
}

type PartProps = Pick<Props, "search" | "onOpen"> & { part: AnswerPart };

/** The text stays plain text. Only this code makes links, and only to homes of this search. */
function PartAboutHomes({ part, search, onOpen }: PartProps) {
  const { text, quote, source, homes, quoted_home: quoted } = part;
  const of = homes.length > 1 ? homes.find((one) => one.id === quoted) : undefined;
  return (
    <div className="part">
      <p>{text}</p>
      {quote && (
        <q lang="da" className="evidence">
          {quote}
        </q>
      )}
      {source && (
        <small>
          From the text of {sourceName(source)}
          {of && ` about ${streetOf(of)}`}
        </small>
      )}
      {homes.length > 0 && (
        <small className="row">
          {homes.map((home) => (
            <HomeLink key={home.id} search={search} home={home.id} onOpen={onOpen}>
              {streetOf(home)}
            </HomeLink>
          ))}
        </small>
      )}
      <Doubts part={part} />
    </div>
  );
}

/** Lets the user pick the homes of an answer, to see them beside each other. */
function HomesOfAnswer({ exchange, search }: { exchange: Exchange; search: number }) {
  const picks = usePicks(search);
  const homes = new Map(exchange.parts.flatMap((part) => part.homes).map((home) => [home.id, home]));
  if (exchange.state !== "done" || homes.size === 0) return null;
  return (
    <ul className="questions" aria-label="Homes in this answer">
      {[...homes.values()].map((home) => (
        <li key={home.id}>
          <span>{streetOf(home)}</span>
          <PickButton isInList home={{ id: home.id, street: streetOf(home) }} picks={picks} />
        </li>
      ))}
    </ul>
  );
}

const streetOf = (home: { address: string }) => home.address.split(",")[0] ?? home.address;
