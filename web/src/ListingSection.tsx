import { useRef } from "react";

import { useApart, type House } from "./api";
import { formatNumber, sourceName } from "./format";
import { goTo } from "./route";

/** The other listings of this home, and the homes that may be the same one. */
export function ListingSection({ search, house }: { search: number; house: House }) {
  const { mutate, isPending, error } = useApart();
  const heading = useRef<HTMLHeadingElement>(null);
  // The button that the user pressed goes away, so the focus moves to the start of its section.
  const onSuccess = () => heading.current?.focus();
  const { other_listings: others, related } = house;
  if (others.length === 0 && related.length === 0) return null;
  return (
    <section aria-labelledby="listings">
      <h2 id="listings" ref={heading} tabIndex={-1}>
        Listings of this home
      </h2>
      {others.length > 0 && (
        <ul className="listings">
          {others.map(({ source, url, is_shown: isShown, combined_from: from }, index) => (
            <li key={index} className="row">
              <span>
                {url === null ? (
                  `${sourceName(source)} ${isShown ? "shows it too" : "no longer shows it"}`
                ) : (
                  <>
                    Also for sale at{" "}
                    <a href={url} target="_blank" rel="noreferrer">
                      {sourceName(source)}
                    </a>
                    {!isShown && ", which no longer shows it"}
                  </>
                )}
              </span>
              {from !== null && (
                <button
                  disabled={isPending}
                  onClick={() => {
                    mutate({ home: from, isApart: true }, { onSuccess });
                  }}
                >
                  Not the same home
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {related.map((home) => (
        <p key={home.id} className="row">
          <span>
            {home.is_kept_apart ? "You keep this home apart from " : "This may be the same home as "}
            <button
              className="link"
              onClick={() => {
                goTo({ view: "home", search, home: home.id });
              }}
            >
              {home.street}
            </button>
            {`, ${home.postcode}, on ${home.sources.map(sourceName).join(" and ")}`}
            {home.price !== null && ` for ${formatNumber(home.price)} kr.`}
          </span>
          {home.is_kept_apart && (
            <button
              disabled={isPending}
              onClick={() => {
                mutate({ home: house.id, isApart: false }, { onSuccess });
              }}
            >
              Compare the addresses again
            </button>
          )}
        </p>
      ))}
      {error && <p role="alert">{error.message}</p>}
    </section>
  );
}
