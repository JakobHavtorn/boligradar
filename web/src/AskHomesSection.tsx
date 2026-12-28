import { LOOKED_UP_IN_ALL, type AnswerPart, type Exchange } from "./ask";
import { Conversation, Doubts } from "./Conversation";
import { sourceName } from "./format";
import { useModel } from "./model";
import { PickButton } from "./PickControls";
import type { Picks } from "./picks";
import { pathOf } from "./route";

interface Props {
  search: number;
  picks: Picks;
  onOpen: (home: number) => void;
}

const openKey = (search: number) => `boligradar:asks-homes:${search}`;

/** Asks the model about all homes of a search. It stays closed until the user needs it. */
export function AskHomesSection({ search, picks, onOpen }: Props) {
  const { data: model } = useModel();
  if (!model?.is_on) return null;
  return (
    <details
      className="ask-homes"
      // So it is still open when the user comes back from a home of an answer.
      open={sessionStorage.getItem(openKey(search)) !== null}
      onToggle={(event) => {
        if (event.currentTarget.open) sessionStorage.setItem(openKey(search), "1");
        else sessionStorage.removeItem(openKey(search));
      }}
    >
      <summary>Ask about these homes</summary>
      <Conversation
        search={search}
        home={null}
        title="Ask about these homes"
        example="Which three have the best garden for children, and why?"
        nameOf={(tool) => LOOKED_UP_IN_ALL[tool] ?? tool}
        showPart={(part) => <PartAboutHomes part={part} search={search} onOpen={onOpen} />}
        showMore={(exchange) => <HomesOfAnswer exchange={exchange} picks={picks} />}
      />
    </details>
  );
}

/** The text stays plain text. Only this code makes links, and only to homes of this search. */
function PartAboutHomes({ part, search, onOpen }: Pick<Props, "search" | "onOpen"> & { part: AnswerPart }) {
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
            <a
              key={home.id}
              href={pathOf({ view: "home", search, home: home.id })}
              onClick={(event) => {
                if (event.metaKey || event.ctrlKey || event.shiftKey) return; // a new tab or window
                event.preventDefault();
                onOpen(home.id);
              }}
            >
              {streetOf(home)}
            </a>
          ))}
        </small>
      )}
      <Doubts part={part} />
    </div>
  );
}

/** Lets the user pick the homes of an answer, to see them beside each other. */
function HomesOfAnswer({ exchange, picks }: { exchange: Exchange; picks: Picks }) {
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
