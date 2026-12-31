import { Star, Tags as TagsIcon } from "lucide-react";
import { useId, useState } from "react";

import { Dialog } from "./Dialog";
import { RemoveButton } from "./editor/RemoveButton";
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
  const list = useId();
  const [typed, setTyped] = useState("");
  const [problem, setProblem] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const own = tags.of(home.id).filter((tag) => !tag.is_favourite);
  const others = tags.all.filter((tag) => !tag.is_favourite && !own.includes(tag));
  const addTyped = async () => {
    const name = typed.trim();
    if (!name) return;
    const known = tags.all.find((tag) => tag.name.toLocaleLowerCase() === name.toLocaleLowerCase());
    setProblem("");
    try {
      const tag = known ?? (await tags.add({ name, colour: nextColour(tags.all) }));
      tags.put(home.id, tag.id);
      // The user may have typed the next tag already.
      setTyped((now) => (now.trim() === name ? "" : now));
    } catch (error) {
      setProblem(t.cannotStore(error instanceof Error ? error.message : ""));
    }
  };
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
      <input
        type="text"
        className="tag-field"
        list={list}
        maxLength={40}
        placeholder={t.add}
        aria-label={t.addTo(home.street)}
        value={typed}
        onChange={(event) => {
          setTyped(event.target.value);
        }}
        onKeyDown={(event) => {
          if (event.key !== "Enter") return;
          event.preventDefault();
          void addTyped();
        }}
      />
      <datalist id={list}>
        {others.map((tag) => (
          <option key={tag.id} value={tag.name} />
        ))}
      </datalist>
      <button
        className="link"
        onClick={() => {
          setIsEditing(true);
        }}
      >
        <TagsIcon aria-hidden /> {t.edit}
      </button>
      {(problem || tags.error) && <p role="alert">{problem || t.cannotStore(tags.error?.message ?? "")}</p>}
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
