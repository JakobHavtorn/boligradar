import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { send } from "./api";
import { COLLECTION } from "./collection";

/** The key for the address service, which also gives borders and the postcodes of a drawing. */
export interface AddressKey {
  /** "unknown" when the service did not answer. Then the key can still be good. */
  state: "works" | "missing" | "refused" | "unknown";
  account_url: string;
  guide_url: string;
}

const KEY = ["address-key"];
const HOUR = 3_600_000;
const HIDDEN = "boligradar:no-key";

export const useAddressKey = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => send<AddressKey>("/api/address-key"),
    staleTime: HOUR,
    refetchInterval: HOUR,
  });

/** Says that the key has stopped working or is not there, and leads to the page that helps. */
export function KeyNotice() {
  const client = useQueryClient();
  const { data: key } = useAddressKey();
  const [isHidden, setIsHidden] = useState(() => localStorage.getItem(HIDDEN) !== null);
  const check = useMutation({
    mutationFn: () => send<AddressKey>("/api/address-key/check", "POST"),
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
      <section className="alert key-notice" aria-label="Key for addresses">
        <p role="alert">
          <b>Your key for addresses does not work.</b> It has probably expired. Until you renew it, new homes
          are not on the map, and you cannot draw a region.
        </p>
        <p className="row">
          <a href={key.account_url} target="_blank" rel="noreferrer">
            Renew it at Dataforsyningen
          </a>
          {again}
          {result}
        </p>
        <small>
          There, choose &quot;API-nøgler&quot; and press &quot;Forny udløbsdato&quot;. The key stays the same.
        </small>
      </section>
    );
  }
  if (key?.state === "missing" && !isHidden) {
    return (
      <section className="alert key-notice" aria-label="Key for addresses">
        <p>
          <b>There is no key for addresses.</b> With a free key, you see all homes on the map and can draw
          regions. The rest works without it.
        </p>
        <p className="row">
          <a href={key.guide_url} target="_blank" rel="noreferrer">
            How to get a key at Dataforsyningen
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
        <small>README.md tells where to save the key, under &quot;Addresses&quot;.</small>
      </section>
    );
  }
  return null;
}
