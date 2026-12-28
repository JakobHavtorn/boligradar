import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { send } from "./api";
import { COLLECTION } from "./collection";

/** The key for the public registers: addresses, borders, buildings and more. */
export interface RegisterKey {
  /** "unknown" when the service did not answer. Then the key can still be good. */
  state: "works" | "missing" | "refused" | "unknown";
  account_url: string;
  guide_url: string;
}

const KEY = ["register-key"];
const HOUR = 3_600_000;
const HIDDEN = "boligradar:no-key";

export const useRegisterKey = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => send<RegisterKey>("/api/register-key"),
    staleTime: HOUR,
    refetchInterval: HOUR,
  });

/** Says that the key has stopped working or is not there, and leads to the page that helps. */
export function KeyNotice() {
  const client = useQueryClient();
  const { data: key } = useRegisterKey();
  const [isHidden, setIsHidden] = useState(() => localStorage.getItem(HIDDEN) !== null);
  const check = useMutation({
    mutationFn: () => send<RegisterKey>("/api/register-key/check", "POST"),
    onSuccess: (now) => {
      client.setQueryData(KEY, now);
      void client.invalidateQueries({ queryKey: ["drawings"] });
      void client.invalidateQueries({ queryKey: COLLECTION });
    },
  });
  const again = (
    <button
      disabled={check.isPending}
      onClick={() => {
        check.mutate();
      }}
    >
      Check again
    </button>
  );
  const result = check.isSuccess && !check.isPending && (
    <span role="status">
      {check.data.state === "unknown" ? "The service does not answer now." : "Still the same."}
    </span>
  );
  if (key?.state === "refused") {
    return (
      <section className="alert key-notice" aria-label="Key for public registers">
        <p role="alert">
          <b>Your key for the public registers does not work.</b> It may have expired. Until it works, new
          homes are not on the map, and you cannot draw a region.
        </p>
        <p className="row">
          <a href={key.account_url} target="_blank" rel="noreferrer">
            Look at it on Datafordeler
          </a>
          {again}
          {result}
        </p>
        <small>
          A key lasts two years, and you can renew it before it ends. A new key works after about 15 minutes.
        </small>
      </section>
    );
  }
  if (key?.state === "missing" && !isHidden) {
    return (
      <section className="alert key-notice" aria-label="Key for public registers">
        <p>
          <b>There is no key for the public registers.</b> With a free key, you see all homes on the map and
          can draw regions. The rest works without it.
        </p>
        <p className="row">
          <a href={key.guide_url} target="_blank" rel="noreferrer">
            How to get a key on Datafordeler
          </a>
          {again}
          <button
            onClick={() => {
              localStorage.setItem(HIDDEN, "hidden");
              setIsHidden(true);
            }}
          >
            Do not show this again
          </button>
          {result}
        </p>
        <small>README.md tells where to save the key, under &quot;The key for public registers&quot;.</small>
      </section>
    );
  }
  return null;
}
