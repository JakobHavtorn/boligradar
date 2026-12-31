import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { LabelPartView, LabelView, QuestionView } from "./server";

export type LabelQuestion = QuestionView;

/** One text or some photos of a home. */
export type LabelPart = LabelPartView;

export type Labels = LabelView;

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
