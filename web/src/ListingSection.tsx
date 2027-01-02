import { useRef } from "react";

import { useApart, type House } from "./api";
import { formatNumber, sourceName } from "./format";
import { goTo } from "./route";
import { texts } from "./texts";

/** The other listings of this home, and the homes that may be the same one. */
export function ListingSection({ search, house }: { search: number; house: House }) {
  const { mutate, isPending, error } = useApart();
  const words = texts().home.listings;
  const heading = useRef<HTMLHeadingElement>(null);
  // The button that the user pressed goes away, so the focus moves to the start of its section.
  const onSuccess = () => heading.current?.focus();
  const { other_listings: others, related } = house;
  if (others.length === 0 && related.length === 0) return null;
  return (
    <section aria-labelledby="listings">
      <h3 id="listings" ref={heading} tabIndex={-1}>
        {words.title}
      </h3>
      {others.length > 0 && (
        <ul className="listings">
          {others.map(({ source, url, is_shown: isShown, combined_from: from }, index) => (
            <li key={index} className="row">
              <span>
                {url === null ? (
                  `${sourceName(source)} ${isShown ? words.showsToo : words.noLonger}`
                ) : (
                  <>
                    {words.alsoAt}
                    <a href={url} target="_blank" rel="noreferrer">
                      {sourceName(source)}
                    </a>
                    {!isShown && words.noLongerWhich}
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
                  {words.notSame}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {related.map((home) => (
        <p key={home.id} className="row">
          <span>
            {home.is_kept_apart ? words.keptApart : words.mayBeSame}
            <button
              className="link"
              onClick={() => {
                goTo({ view: "home", search, home: home.id });
              }}
            >
              {home.street}
            </button>
            {words.on(home.postcode, home.sources.map(sourceName))}
            {home.price !== null && words.price(formatNumber(home.price))}
          </span>
          {home.is_kept_apart && (
            <button
              disabled={isPending}
              onClick={() => {
                mutate({ home: house.id, isApart: false }, { onSuccess });
              }}
            >
              {words.compareAgain}
            </button>
          )}
        </p>
      ))}
      {error && <p role="alert">{error.message}</p>}
    </section>
  );
}
