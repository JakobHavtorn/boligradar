import { useEffect, useRef, useState } from "react";

import type { House, ListingPhoto } from "./api";

/** The photos of the listing. The browser gets them from the site of the agent when the user opens the home. */
export function PhotoSection({ house }: { house: House }) {
  const [failed, setFailed] = useState<ReadonlySet<string>>(new Set());
  const [open, setOpen] = useState<number>();
  const photos = house.photos.filter((photo) => !failed.has(photo.url));
  if (house.photos.length === 0) return null;
  return (
    <section aria-labelledby="photos">
      <h2 id="photos">Photos</h2>
      {photos.length === 0 && <p>The site of the agent did not give the photos. The listing has them.</p>}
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
  const dialog = useRef<HTMLDialogElement>(null);
  const [at, setAt] = useState(first);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  const shown = Math.min(at, photos.length - 1);
  const photo = photos[shown];
  const step = (by: number) => {
    setAt((shown + by + photos.length) % photos.length);
  };
  return (
    <dialog
      ref={dialog}
      className="large-photo"
      aria-label="Photo"
      onClose={onClose}
      onKeyDown={(event) => {
        if (event.key === "ArrowLeft") step(-1);
        if (event.key === "ArrowRight") step(1);
      }}
    >
      {photo && <img src={photo.url} alt={nameOf(photo, shown)} referrerPolicy="no-referrer" />}
      <form method="dialog" className="row">
        <span role="status">
          {shown + 1} of {photos.length}
          {photo?.caption ? `, ${photo.caption}` : ""}
        </span>
        <button
          type="button"
          onClick={() => {
            step(-1);
          }}
        >
          Previous photo
        </button>
        <button
          type="button"
          onClick={() => {
            step(1);
          }}
        >
          Next photo
        </button>
        <button>Close</button>
      </form>
    </dialog>
  );
}

const nameOf = ({ caption, is_floor_plan: isPlan }: ListingPhoto, at: number) =>
  caption ?? `${isPlan ? "Floor plan" : "Photo"} ${at + 1}`;
