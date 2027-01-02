import { useEffect, useEffectEvent, useState } from "react";

import { Dialog } from "./Dialog";
import type { House, ListingPhoto } from "./api";
import { texts } from "./texts";

/** The photos of the listing. The browser gets them from the site of the agent when the user opens the home. */
export function PhotoSection({ house }: { house: House }) {
  const [failed, setFailed] = useState<ReadonlySet<string>>(new Set());
  const [open, setOpen] = useState<number>();
  const photos = house.photos.filter((photo) => !failed.has(photo.url));
  if (house.photos.length === 0) return null;
  return (
    <section aria-labelledby="photos">
      <h2 id="photos" className="visually-hidden">
        {texts().home.photos.title}
      </h2>
      {photos.length === 0 && <p>{texts().home.photos.failed}</p>}
      <ul className="photos">
        {photos.map((photo, at) => (
          <li key={photo.url}>
            <button
              onClick={() => {
                setOpen(at);
              }}
            >
              <img
                src={photo.url}
                alt={nameOf(photo, at)}
                loading="lazy"
                referrerPolicy="no-referrer"
                onError={() => {
                  setFailed((before) => new Set(before).add(photo.url));
                }}
              />
            </button>
          </li>
        ))}
      </ul>
      {open !== undefined && photos.length > 0 && (
        <LargePhoto
          photos={photos}
          first={open}
          onClose={() => {
            setOpen(undefined);
          }}
        />
      )}
    </section>
  );
}

/** One photo in the whole window. The arrow keys show the others. */
function LargePhoto({
  photos,
  first,
  onClose,
}: {
  photos: ListingPhoto[];
  first: number;
  onClose: () => void;
}) {
  const [at, setAt] = useState(first);
  const shown = Math.min(at, photos.length - 1);
  const photo = photos[shown];
  const words = texts().home.photos;
  const step = (by: number) => {
    setAt((shown + by + photos.length) % photos.length);
  };
  // On the document, because a click on the photo takes the focus away from the buttons.
  const onKeyDown = useEffectEvent(({ key }: KeyboardEvent) => {
    if (key === "ArrowLeft") step(-1);
    if (key === "ArrowRight") step(1);
  });
  useEffect(() => {
    const listener = (event: KeyboardEvent) => {
      onKeyDown(event);
    };
    document.addEventListener("keydown", listener);
    return () => {
      document.removeEventListener("keydown", listener);
    };
  }, []);
  return (
    <Dialog className="large-photo" aria-label={words.photo} onClose={onClose}>
      {photo && <img src={photo.url} alt={nameOf(photo, shown)} referrerPolicy="no-referrer" />}
      <form method="dialog" className="row">
        <span role="status">
          {words.numberOf(shown + 1, photos.length)}
          {photo?.caption ? `, ${photo.caption}` : ""}
        </span>
        <button
          type="button"
          onClick={() => {
            step(-1);
          }}
        >
          {words.previous}
        </button>
        <button
          type="button"
          onClick={() => {
            step(1);
          }}
        >
          {words.next}
        </button>
        <button>{words.close}</button>
      </form>
    </Dialog>
  );
}

const nameOf = ({ caption, is_floor_plan: isPlan }: ListingPhoto, at: number) =>
  caption ?? `${isPlan ? texts().home.photos.floorPlan : texts().home.photos.photo} ${at + 1}`;
