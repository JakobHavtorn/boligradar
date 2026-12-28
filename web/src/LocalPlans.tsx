import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";

import { send, type LocalPlan } from "./api";
import type { HomeDocument } from "./documents";

/** How far the fetching of local plans is. */
export interface LocalPlansState {
  /** In the settings. */
  is_on: boolean;
  /** Plans that we have not asked for yet. */
  waiting: number;
  is_fetching: boolean;
  is_stopped: boolean;
  problem: string | null;
  fetched: number;
  /** Of the fetched ones, those that are only pictures. */
  without_text: number;
  failed: { url: string; problem: string }[];
}

const PLANS = ["local-plans"];
const READS_EVERY = 5_000;
const LOOKS_EVERY = 60_000;
const SECONDS_EACH = 12;

function useLocalPlans() {
  const client = useQueryClient();
  const { data: state } = useQuery({
    queryKey: PLANS,
    queryFn: () => send<LocalPlansState>("/api/local-plans"),
    refetchInterval: ({ state: { data } }) => {
      if (!data?.is_on) return false;
      return data.is_fetching ? READS_EVERY : LOOKS_EVERY;
    },
  });
  const fetched = state?.fetched;
  useEffect(() => {
    void client.invalidateQueries({ queryKey: ["house"] });
  }, [client, fetched]);
  const { mutate, isPending } = useMutation({
    mutationFn: (method: "POST" | "DELETE") => send<LocalPlansState>("/api/local-plans", method),
    onSuccess: (now) => {
      client.setQueryData(PLANS, now);
    },
  });
  return { state, change: mutate, isPending };
}

/** Says how many local plans are left, and stops or continues. */
export function PlanProgress() {
  const { state, change, isPending } = useLocalPlans();
  if (!state?.is_on) return null;
  const { waiting, is_fetching: isFetching, is_stopped: isStopped, problem, failed } = state;
  const isHeld = !isFetching && (isStopped || problem !== null) && waiting > 0;
  if (!isFetching && !isHeld && failed.length === 0) return null;
  return (
    <div className="row">
      {isFetching && (
        <span role="status">
          Gets local plans slowly: {waiting} left, about {inMinutes(waiting)}
        </span>
      )}
      {isHeld && (
        <span role={isStopped ? "status" : "alert"}>
          {isStopped ? "You stopped the local plans." : `Local plans wait: ${problem ?? ""}.`} {waiting} left
        </span>
      )}
      {!isFetching && !isHeld && (
        <span>
          {failed.length === 1 ? "1 local plan" : `${failed.length} local plans`} could not be fetched. The
          pages of the homes say why.
        </span>
      )}
      <button
        disabled={isPending}
        onClick={() => {
          change(isFetching ? "DELETE" : "POST");
        }}
      >
        {isFetching ? "Stop the plans" : isStopped ? "Go on" : "Try the plans again"}
      </button>
    </div>
  );
}

function inMinutes(plans: number): string {
  const minutes = Math.ceil((plans * SECONDS_EACH) / 60);
  return minutes === 1 ? "1 minute" : `${minutes} minutes`;
}

/** Says whether the documents of the plans at a home are here, and what the user can do. */
export function PlanDocuments({ plans, documents }: { plans: LocalPlan[]; documents: HomeDocument[] }) {
  const { state } = useLocalPlans();
  const missing = plans.filter(({ url }) => url && !documents.some((one) => one.url === url));
  if (!state || missing.length === 0) return null;
  const byHand = "Open the plan, save it, and add the file under Documents.";
  if (!state.is_on) {
    return (
      <p>
        <small>
          A model can find the rules in a plan. {byHand} Boligradar does not get it for you, because the
          server of the plans refuses programs. When the authority allows it for you, you can switch it on.
          README.md tells how.
        </small>
      </p>
    );
  }
  const failed = state.failed.filter((one) => missing.some(({ url }) => url === one.url));
  return (
    <>
      {failed.map(({ url, problem }) => (
        <p key={url}>
          <span className="unknown">The document of the plan could not be fetched:</span> {problem}. {byHand}
        </p>
      ))}
      {failed.length < missing.length && (
        <p>
          <small>
            The document of the plan is not here. Boligradar gets it when the home fits the limits of a
            search, one plan at a time. If you removed it, it does not come back. {byHand}
          </small>
        </p>
      )}
    </>
  );
}
