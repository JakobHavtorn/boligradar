import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { write } from "./texts";

import { send, type LocalPlan } from "./api";
import type { HomeDocument } from "./documents";
import { texts } from "./texts";
import type { LocalPlansView } from "./server";

/** How far the fetching of local plans is. */
export type LocalPlansState = LocalPlansView;

const PLANS = ["local-plans"];
const READS_EVERY = 5_000;
const LOOKS_EVERY = 60_000;
const SECONDS_EACH = 12;

export function useLocalPlans() {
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
  const words = texts().home.localPlans;
  const { waiting, is_fetching: isFetching, is_stopped: isStopped, problem, failed } = state;
  const isHeld = !isFetching && (isStopped || problem !== null) && waiting > 0;
  if (!isFetching && !isHeld && failed.length === 0) return null;
  return (
    <div className="row">
      {isFetching && <span role="status">{words.getsSlowly(waiting, inMinutes(waiting))}</span>}
      {isHeld && (
        <span role={isStopped ? "status" : "alert"}>
          {isStopped ? words.stopped : words.waits(problem ? write(problem) : "")} {words.left(waiting)}
        </span>
      )}
      {!isFetching && !isHeld && <span>{words.couldNotFetch(failed.length)}</span>}
      <button
        disabled={isPending}
        onClick={() => {
          change(isFetching ? "DELETE" : "POST");
        }}
      >
        {isFetching ? words.stop : isStopped ? words.continue : words.tryAgain}
      </button>
    </div>
  );
}

function inMinutes(plans: number): string {
  const minutes = Math.ceil((plans * SECONDS_EACH) / 60);
  return texts().home.localPlans.minutes(minutes);
}

/** Says whether the documents of the plans at a home are here, and what the user can do. */
export function PlanDocuments({ plans, documents }: { plans: LocalPlan[]; documents: HomeDocument[] }) {
  const { state } = useLocalPlans();
  const words = texts().home.localPlans;
  const missing = plans.filter(({ url }) => url && !documents.some((one) => one.url === url));
  if (!state || missing.length === 0) return null;
  const byHand = words.byHand;
  if (!state.is_on) {
    return (
      <p>
        <small>{words.notOn(byHand)}</small>
      </p>
    );
  }
  const failed = state.failed.filter((one) => missing.some(({ url }) => url === one.url));
  return (
    <>
      {failed.map(({ url, problem }) => (
        <p key={url}>
          <span className="unknown">{words.fetchProblem(problem ? write(problem) : "", byHand)}</span>
        </p>
      ))}
      {failed.length < missing.length && (
        <p>
          <small>{words.notHere(byHand)}</small>
        </p>
      )}
    </>
  );
}
