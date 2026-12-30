import { AnswerTable } from "./AnswerTable";
import type { Field } from "./api";
import { LOOKED_UP_IN_ALL, type AnswerPart, type Exchange, type NamedHome } from "./ask";
import type { ShownPart } from "./AnswerText";
import { ALL_SEARCHES } from "./chats";
import { Conversation, type ConversationProps } from "./Conversation";
import { sourceName } from "./format";
import { HomeLink, type OpenHome } from "./HomeLink";
import { NamedText, splitAtStreets, streetOf } from "./NamedText";
import { PickButton } from "./PickControls";
import { usePicks } from "./picks";
import type { Source } from "./Sources";

type Props = Pick<ConversationProps, "name" | "onModel"> & {
  /** The search of the page, which a home without its own search opens in. */
  search: number;
  fields: Map<string, Field>;
  onOpen: OpenHome;
  onShowHomes: (homes: number[]) => void;
};

/** The questions about all homes of a search. */
export function SearchConversation({ search, name, fields, onModel, onOpen, onShowHomes }: Props) {
  return (
    <Conversation
      subject={{ search, home: null }}
      name={name}
      fields={fields}
      example="Which three have the best garden for children, and why?"
      nameOf={(tool) => LOOKED_UP_IN_ALL[tool] ?? tool}
      sourceOf={sourceOf}
      showWords={(words, { part, exchange }) => (
        // The homes of this part come first, for when two homes have the same street and number.
        <NamedText
          text={words}
          homes={[...part.homes, ...homesOf(exchange)]}
          search={search}
          onOpen={onOpen}
        />
      )}
      showBelow={(shown) => <BelowPart {...shown} search={search} fields={fields} onOpen={onOpen} />}
      showMore={(exchange) => <HomesOfAnswer exchange={exchange} search={search} />}
      showActions={(exchange) => <MapButton homes={homesOf(exchange)} onShowHomes={onShowHomes} />}
      onModel={onModel}
    />
  );
}

/**
 * The questions about the homes of all searches. Each home links to the search that the model looked in.
 * The homes of an answer can be in several searches, so there is no map and no pick.
 */
export function AllSearchesConversation({
  search,
  fields,
  onModel,
  onOpen,
}: Omit<Props, "name" | "onShowHomes">) {
  return (
    <Conversation
      subject={ALL_SEARCHES}
      name="all searches"
      fields={fields}
      example="Which homes in all our searches are near a forest and within our budget?"
      nameOf={(tool) => LOOKED_UP_IN_ALL[tool] ?? tool}
      sourceOf={sourceOf}
      showWords={(words, { part, exchange }) => (
        <NamedText
          text={words}
          homes={[...part.homes, ...homesOf(exchange)]}
          search={search}
          onOpen={onOpen}
        />
      )}
      showBelow={(shown) => <BelowPart {...shown} search={search} fields={fields} onOpen={onOpen} />}
      showMore={() => null}
      onModel={onModel}
    />
  );
}

function sourceOf({ source, homes, quoted_home: quoted }: AnswerPart): Source | null {
  if (!source) return null;
  const home = homes.find((one) => one.id === quoted);
  return {
    key: `${source} ${quoted}`,
    label: "Listing",
    name: `The text of ${sourceName(source)}${home ? ` about ${streetOf(home)}` : ""}`,
  };
}

/** Each home of an answer once, in the order of the answer. */
const homesOf = ({ parts }: Exchange): NamedHome[] => [
  ...new Map(
    parts
      .flatMap(({ homes, table }) => [...homes, ...(table?.rows.map((row) => row.home) ?? [])])
      .map((home) => [home.id, home]),
  ).values(),
];

type BelowProps = Pick<Props, "search" | "fields" | "onOpen"> & ShownPart;

function BelowPart({ part, exchange, search, fields, onOpen }: BelowProps) {
  const { homes, table } = part;
  const all = homesOf(exchange);
  const isNamed = ({ id }: NamedHome) =>
    exchange.parts.some(
      (one) =>
        one.table?.rows.some(({ home }) => home.id === id) ||
        splitAtStreets(one.text, all).some(({ home }) => home?.id === id),
    );
  const unnamed = homes.filter((home) => !isNamed(home));
  return (
    <>
      {unnamed.length > 0 && (
        <small>
          {unnamed.map((home, at) => (
            <span key={home.id}>
              {at > 0 && ", "}
              <HomeLink search={home.search ?? search} home={home.id} onOpen={onOpen}>
                {streetOf(home)}
              </HomeLink>
            </span>
          ))}
        </small>
      )}
      {table && <AnswerTable table={table} search={search} fields={fields} onOpen={onOpen} />}
    </>
  );
}

/** Lets the user pick the homes of an answer, to see them beside each other. */
function HomesOfAnswer({ exchange, search }: { exchange: Exchange; search: number }) {
  const picks = usePicks(search);
  const homes = homesOf(exchange);
  if (exchange.state !== "done" || homes.length === 0) return null;
  return (
    <div className="answer-picks">
      <small>Pick to compare</small>
      <ul aria-label="Homes in this answer">
        {homes.map((home) => (
          <li key={home.id}>
            <PickButton isInList home={{ id: home.id, street: streetOf(home) }} picks={picks} />
          </li>
        ))}
      </ul>
    </div>
  );
}

type MapProps = Pick<Props, "onShowHomes"> & { homes: NamedHome[] };

const MapButton = ({ homes, onShowHomes }: MapProps) =>
  homes.length > 0 && (
    <button
      onClick={() => {
        onShowHomes(homes.map(({ id }) => id));
      }}
    >
      {homes.length === 1 ? "Show this home on the map" : "Show these homes on the map"}
    </button>
  );
