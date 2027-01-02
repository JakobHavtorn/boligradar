import { Star, Tags as TagsIcon } from "lucide-react";
import { useEffect, useId, useState, type KeyboardEvent, type ReactNode } from "react";

import { Dialog } from "./Dialog";
import { RemoveButton } from "./editor/RemoveButton";
import { isSameTag, matchRule, matchedLetters } from "./tagMatch";
import { TAG_COLOURS, type Tag, type TagColour, type Tags } from "./tags";
import { texts } from "./texts";

interface HomeProps {
  home: { id: number; street: string };
  tags: Tags;
}

const starTitle = (tags: Tags, { id, street }: HomeProps["home"]) =>
  tags.isFavourite(id) ? texts().tags.unstar(street) : texts().tags.star(street);

/** Stars a home in a list. It is no stop for Tab, because the key f does the same for the current home. */
export function StarBox({ home, tags }: HomeProps) {
  const isOn = tags.isFavourite(home.id);
  return (
    <button
      className={`star-box${isOn ? " on" : ""}`}
      tabIndex={-1}
      aria-pressed={isOn}
      aria-label={starTitle(tags, home)}
      title={starTitle(tags, home)}
      disabled={!tags.favourite}
      onClick={(event) => {
        event.stopPropagation(); // The item around it opens the home.
        tags.toggleFavourite(home.id);
      }}
    >
      <Star aria-hidden fill={isOn ? "currentColor" : "none"} />
    </button>
  );
}

/** Stars the one home that the page is about. */
export function StarButton({ home, tags }: HomeProps) {
  const isOn = tags.isFavourite(home.id);
  return (
    <button
      className={isOn ? "star-button on" : "star-button"}
      aria-pressed={isOn}
      title={starTitle(tags, home)}
      disabled={!tags.favourite}
      onClick={() => {
        tags.toggleFavourite(home.id);
      }}
    >
      <Star aria-hidden fill={isOn ? "currentColor" : "none"} /> {texts().tags.favourite}
    </button>
  );
}

/** The tags of a home in a list, without the favourite, which has its star. */
export function TagMarks({ home, tags }: HomeProps) {
  const shown = tags.of(home.id).filter((tag) => !tag.is_favourite);
  if (shown.length === 0) return null;
  return (
    <span className="own-tags" aria-label={texts().tags.tagsOf(home.street)}>
      {shown.map((tag) => (
        <span key={tag.id} className={`own-tag ${tag.colour}`}>
          {tag.name}
        </span>
      ))}
    </span>
  );
}

/** The tags of the home on its page: take one away, add one that exists, or make a new one. */
export function TagRow({ home, tags }: HomeProps) {
  const t = texts().tags;
  const [isEditing, setIsEditing] = useState(false);
  const own = tags.of(home.id).filter((tag) => !tag.is_favourite);
  return (
    <div className="tag-row" role="group" aria-label={t.tagsOf(home.street)}>
      {own.map((tag) => (
        <span key={tag.id} className={`own-tag ${tag.colour}`}>
          {tag.name}
          <RemoveButton
            label={t.takeAway(tag.name)}
            onRemove={() => {
              tags.toggle(home.id, tag.id);
            }}
          />
        </span>
      ))}
      <TagField home={home} tags={tags} />
      <button
        className="link"
        onClick={() => {
          setIsEditing(true);
        }}
      >
        <TagsIcon aria-hidden /> {t.edit}
      </button>
      {tags.error && <p role="alert">{t.cannotStore(tags.error.message)}</p>}
      {isEditing && (
        <TagDialog
          tags={tags}
          onClose={() => {
            setIsEditing(false);
          }}
        />
      )}
    </div>
  );
}

/** One line in the list of the tag field: a tag that matches, or the making of a new one. */
interface Line {
  id: string;
  node: ReactNode;
  add: () => void;
}

/** The name of a tag with the letters that the typed text matched in bold. */
function TagText({ name, typed }: { name: string; typed: string }) {
  const marks = matchedLetters(typed, name);
  if (!marks) return name;
  const parts: { letters: string; isBold: boolean }[] = [];
  Array.from(name).forEach((letter, at) => {
    const part = parts.at(-1);
    if (part && part.isBold === marks[at]) part.letters += letter;
    else parts.push({ letters: letter, isBold: marks[at] ?? false });
  });
  return <>{parts.map((part, at) => (part.isBold ? <b key={at}>{part.letters}</b> : part.letters))}</>;
}

/**
 * The field that adds a tag to a home. It shows the tags that match what the user has typed, as they
 * type, by the rules of `tagMatch`. Enter takes the line that the arrows chose; with no line chosen,
 * Enter adds the typed text, as it always did. The list stays open after a tag is added, for the next one.
 */
function TagField({ home, tags }: HomeProps) {
  const t = texts().tags;
  const list = useId();
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");
  const [isListOpen, setIsListOpen] = useState(false);
  const [chosen, setChosen] = useState<number | null>(null);
  const own = tags.of(home.id).filter((tag) => !tag.is_favourite);
  const others = tags.all.filter((tag) => !tag.is_favourite && !own.includes(tag));
  const name = typed.trim();
  const store = async (wasTyped: string, make: () => Tag | Promise<Tag>) => {
    setProblem("");
    try {
      const tag = await make();
      tags.put(home.id, tag.id);
      // The user may have typed the next tag already.
      setTyped((now) => (now.trim() === wasTyped ? "" : now));
    } catch (error) {
      setProblem(t.cannotStore(error instanceof Error ? error.message : ""));
    }
  };
  // The tags that match, by rule and then by use; with nothing typed, every tag that the home does not have.
  const matched =
    name === ""
      ? [...others].sort((a, b) => b.homes - a.homes)
      : others
          .map((tag) => ({ tag, rule: matchRule(name, tag.name) }))
          .filter((one) => one.rule !== 0)
          .sort((a, b) => a.rule - b.rule || b.tag.homes - a.tag.homes)
          .map((one) => one.tag);
  const isKnown = name !== "" && tags.all.some((tag) => isSameTag(name, tag.name));
  const lines: Line[] = matched.map((tag) => ({
    id: `${list}-${tag.id}`,
    node: (
      <>
        <span className={`own-tag-dot ${tag.colour}`} aria-hidden />
        <TagText name={tag.name} typed={name} />
      </>
    ),
    add: () => {
      void store(name, () => tag);
    },
  }));
  // The making of a new one is the last line, and only when no tag has exactly the typed name.
  if (!isKnown && name !== "")
    lines.push({
      id: `${list}-new`,
      node: t.makeTag(name),
      add: () => {
        void store(name, () => tags.add({ name, colour: nextColour(tags.all) }));
      },
    });
  const isOpen = isListOpen && lines.length > 0;
  const chosenLine = isOpen && chosen !== null ? lines[chosen] : undefined;
  const addTyped = () => {
    if (name === "") return;
    const known = tags.all.find((tag) => isSameTag(name, tag.name));
    void store(name, known ? () => known : () => tags.add({ name, colour: nextColour(tags.all) }));
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      if (chosenLine) chosenLine.add();
      else addTyped();
      return;
    }
    if (event.key === "Escape") {
      event.preventDefault();
      if (isOpen) {
        setIsListOpen(false);
        setChosen(null);
      } else {
        setTyped(""); // The second Escape clears the field.
      }
      return;
    }
    if (!isOpen) return;
    const step = event.key === "ArrowDown" ? 1 : event.key === "ArrowUp" ? -1 : 0;
    if (step === 0) return;
    event.preventDefault();
    setChosen(
      chosen === null
        ? step === 1
          ? 0
          : lines.length - 1
        : Math.min(lines.length - 1, Math.max(0, chosen + step)),
    );
  };
  // The chosen line stays in sight when the list scrolls.
  useEffect(() => {
    document.getElementById(chosenLine?.id ?? "")?.scrollIntoView?.({ block: "nearest" });
  }, [chosenLine?.id]);
  return (
    <>
      <span className="tag-field-wrap">
        <input
          type="text"
          className="tag-field"
          role="combobox"
          aria-haspopup="listbox"
          aria-expanded={isOpen}
          aria-controls={isOpen ? list : undefined}
          aria-autocomplete="list"
          aria-activedescendant={chosenLine?.id}
          maxLength={40}
          placeholder={t.add}
          aria-label={t.addTo(home.street)}
          value={typed}
          onFocus={() => {
            setIsListOpen(true);
          }}
          onBlur={() => {
            setIsListOpen(false);
            setChosen(null);
          }}
          onChange={(event) => {
            setTyped(event.target.value);
            setIsListOpen(true);
            setChosen(null);
          }}
          onKeyDown={onKeyDown}
        />
        {isOpen && (
          <ul className="tag-suggest" id={list} role="listbox" aria-label={t.matching}>
            {lines.map((line, index) => (
              // The keyboard works through the field, which moves the choice with the arrows and picks with Enter.
              // eslint-disable-next-line jsx-a11y/click-events-have-key-events
              <li
                key={line.id}
                id={line.id}
                role="option"
                aria-selected={index === chosen}
                onMouseDown={(event) => {
                  event.preventDefault(); // The field keeps the focus, so choosing does not close the list first.
                }}
                onClick={() => {
                  line.add();
                }}
              >
                {line.node}
              </li>
            ))}
          </ul>
        )}
      </span>
      <span role="status" className="visually-hidden">
        {isOpen ? t.matches(matched.length) : ""}
      </span>
      {problem && <p role="alert">{problem}</p>}
    </>
  );
}

/** The colour that the fewest tags have, so that a new tag stands out from the others. */
function nextColour(all: Tag[]): TagColour {
  const uses = (colour: TagColour) => all.filter((tag) => !tag.is_favourite && tag.colour === colour).length;
  return TAG_COLOURS.reduce((best, colour) => (uses(colour) < uses(best) ? colour : best));
}

/** Renames, recolours and deletes tags, and makes new ones. The favourite is not here: it cannot change. */
export function TagDialog({ tags, onClose }: { tags: Tags; onClose: () => void }) {
  const t = texts().tags;
  const [problem, setProblem] = useState("");
  const [name, setName] = useState("");
  const own = tags.all.filter((tag) => !tag.is_favourite);
  const attempt = async (work: Promise<unknown>) => {
    setProblem("");
    try {
      await work;
      return true;
    } catch (error) {
      setProblem(t.cannotStore(error instanceof Error ? error.message : ""));
      return false;
    }
  };
  return (
    <Dialog onClose={onClose} aria-labelledby="tags-title" className="tag-dialog">
      <h2 id="tags-title">{t.tags}</h2>
      {own.length === 0 && <p>{t.none}</p>}
      <ul>
        {own.map((tag) => (
          <TagLine key={tag.id} tag={tag} tags={tags} attempt={attempt} />
        ))}
      </ul>
      <form
        className="row"
        onSubmit={(event) => {
          event.preventDefault();
          void attempt(tags.add({ name, colour: nextColour(tags.all) })).then((isDone) => {
            if (isDone) setName("");
          });
        }}
      >
        <label>
          {t.newTag}{" "}
          <input
            type="text"
            maxLength={40}
            value={name}
            onChange={(event) => {
              setName(event.target.value);
            }}
          />
        </label>
        <button disabled={!name.trim()}>{t.make}</button>
      </form>
      {problem && <p role="alert">{problem}</p>}
      <form method="dialog">
        <button className="primary">{t.close}</button>
      </form>
    </Dialog>
  );
}

interface LineProps {
  tag: Tag;
  tags: Tags;
  attempt: (work: Promise<unknown>) => Promise<boolean>;
}

/** One tag in the dialog. A new name is stored when the field loses the focus or the user presses Enter. */
function TagLine({ tag, tags, attempt }: LineProps) {
  const t = texts().tags;
  const [name, setName] = useState(tag.name);
  const store = (colour: TagColour) => {
    if (name.trim() === tag.name && colour === tag.colour) return;
    void attempt(tags.change(tag.id, { name, colour })).then((isDone) => {
      if (!isDone) setName(tag.name);
    });
  };
  return (
    <li className="row">
      <span className={`own-tag-dot ${tag.colour}`} aria-hidden />
      <input
        type="text"
        maxLength={40}
        aria-label={t.nameOf(tag.name)}
        value={name}
        onChange={(event) => {
          setName(event.target.value);
        }}
        onBlur={() => {
          store(tag.colour);
        }}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          store(tag.colour);
        }}
      />
      <select
        aria-label={t.colourOf(tag.name)}
        value={tag.colour}
        onChange={(event) => {
          store(event.target.value as TagColour);
        }}
      >
        {TAG_COLOURS.map((colour) => (
          <option key={colour} value={colour}>
            {t.colours[colour]}
          </option>
        ))}
      </select>
      <small>{t.homes(tag.homes)}</small>
      <RemoveButton
        label={t.remove(tag.name)}
        onRemove={() => {
          if (window.confirm(t.askRemove(tag.name, tag.homes))) void attempt(tags.remove(tag.id));
        }}
      />
    </li>
  );
}
