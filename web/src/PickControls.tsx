import { Check, Columns3 } from "lucide-react";
import { MOST_PICKS, type Picks } from "./picks";

interface Props {
  home: { id: number; street: string };
  picks: Picks;
}

const titleOf = (isPicked: boolean, isFull: boolean) => {
  if (isPicked) return "Take away from the picked homes (x)";
  return isFull ? `${MOST_PICKS} homes are picked. Take one away first` : "Pick to compare (x)";
};

/** Picks a home in a list. It is no stop for Tab, because the key x does the same for the current home. */
export function PickBox({ home, picks }: Props) {
  const isPicked = picks.has(home.id);
  return (
    <input
      type="checkbox"
      className="pick"
      tabIndex={-1}
      aria-label={`Pick ${home.street} to compare`}
      title={titleOf(isPicked, picks.isFull)}
      checked={isPicked}
      disabled={!isPicked && picks.isFull}
      onClick={(event) => {
        event.stopPropagation(); // The item around it opens the home.
      }}
      onChange={() => {
        picks.toggle(home.id);
      }}
    />
  );
}

/** Picks the one home that the page is about, or with `isInList` one of several with a button. */
export function PickButton({ home, picks, isInList = false }: Props & { isInList?: boolean }) {
  const isPicked = picks.has(home.id);
  return (
    <button
      aria-label={isInList ? `Pick ${home.street} to compare` : undefined}
      aria-pressed={isPicked}
      disabled={!isPicked && picks.isFull}
      title={titleOf(isPicked, picks.isFull)}
      onClick={() => {
        picks.toggle(home.id);
      }}
    >
      {isInList ? (
        home.street
      ) : isPicked ? (
        <>
          <Check /> Picked
        </>
      ) : (
        <>
          <Columns3 /> Pick to compare
        </>
      )}
    </button>
  );
}

/** Counts the picked homes on every page, also when a limit hides them or they are sold. */
export function PickBar({ picks, onCompare }: { picks: Picks; onCompare: () => void }) {
  const count = picks.homes.length;
  if (count === 0) return null;
  return (
    <section className="picks" aria-label="Picked homes">
      <span role="status">
        <b>
          {count} {count === 1 ? "home" : "homes"} picked
        </b>
        {count === 1 && ". Pick another one to compare"}
        {picks.isFull && ", the most that fit"}
      </span>
      <button disabled={count < 2} onClick={onCompare}>
        <Columns3 /> Compare side by side
      </button>
      <button
        className="link"
        onClick={() => {
          picks.replace([]);
        }}
      >
        Clear
      </button>
    </section>
  );
}
