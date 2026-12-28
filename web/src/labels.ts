import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send, type Value } from "./api";

export interface LabelQuestion {
  key: string;
  label: string;
  ask: string;
  kind: "yes_no" | "category" | "count" | "year";
  options: { value: string; meaning: string }[];
  /** A photo can often show only a yes, because what it does not show can still be there. */
  can_be_no: boolean;
}

/** One text or some photos of a home. */
export interface LabelPart {
  medium: "text" | "photos";
  /** Changes with the text or the photos. */
  version: string;
  text: string | null;
  photos: { path: string | null; caption: string | null }[];
  questions: LabelQuestion[];
  /** What a person says. Null in it means "not stated". */
  label: Record<string, Value | null> | null;
  /** What the model says. It stays out until there is a label. */
  model: Record<string, Value> | null;
}

export interface Labels {
  home: number;
  street: string;
  parts: LabelPart[];
  /** How many homes have a label. */
  labelled: number;
  /** Another home to label. */
  next: number | null;
}

export const useLabels = (home: number) =>
  useQuery({
    queryKey: ["labels", home],
    queryFn: () => send<Labels>(`/api/homes/${home}/labels`),
    // A new text in the middle of the work would empty the form.
    refetchOnWindowFocus: false,
  });

export function useLabelling(home: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({
      medium,
      ...body
    }: Pick<LabelPart, "medium" | "version"> & { facts: LabelPart["label"] }) =>
      send(`/api/homes/${home}/labels/${medium}`, "PUT", body),
    onSuccess: () => client.invalidateQueries({ queryKey: ["labels"] }),
  });
}
