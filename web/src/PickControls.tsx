import { Check, Columns3 } from "lucide-react";
import { MOST_PICKS, type Picks } from "./picks";
import { texts } from "./texts";

interface Props {
  home: { id: number; street: string };
  picks: Picks;
}

const titleOf = (isPicked: boolean, isFull: boolean) => {
  const words = texts().home.picks;
  if (isPicked) return words.takeAway;
  return isFull ? words.full(MOST_PICKS) : words.pick;
};

/** Picks a home in a list. It is no stop for Tab, because the key x does the same for the current home. */
export function PickBox({ home, picks }: Props) {
  const isPicked = picks.has(home.id);
  return (
    <input
      type="checkbox"
      className="pick"
      tabIndex={-1}
      aria-label={texts().home.picks.pickAria(home.street)}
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
  const words = texts().home.picks;
  return (
    <button
      aria-label={isInList ? words.pickAria(home.street) : undefined}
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
          <Check /> {words.picked}
        </>
      ) : (
        <>
          <Columns3 /> {words.pickButton}
        </>
      )}
    </button>
  );
}

/** Counts the picked homes on every page, also when a limit hides them or they are sold. */
export function PickBar({ picks, onCompare }: { picks: Picks; onCompare: () => void }) {
  const words = texts().home.picks;
  const count = picks.homes.length;
  if (count === 0) return null;
  return (
    <section className="picks" aria-label={words.pickedHomes}>
      <span role="status">
        <b>{words.pickedCount(count)}</b>
        {count === 1 && words.pickAnother}
        {picks.isFull && words.mostThatFit}
      </span>
      <button disabled={count < 2} onClick={onCompare}>
        <Columns3 /> {words.compare}
      </button>
      <button
        className="link"
        onClick={() => {
          picks.replace([]);
        }}
      >
        {words.clear}
      </button>
    </section>
  );
}
