import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { send } from "./api";
import type { Sentence } from "./api";
import type { OwnQuestionView } from "./server";

/** A question that the household asks of every home. Its answer is a field with the same key. */
export type OwnQuestion = OwnQuestionView;

export const OWN_QUESTIONS = ["own-questions"];

export function useOwnQuestions() {
  const client = useQueryClient();
  const { data: questions = [] } = useQuery({
    queryKey: OWN_QUESTIONS,
    queryFn: () => send<OwnQuestion[]>("/api/own-questions"),
  });
  // A question is a field, and removing it changes the searches that use it.
  const onSuccess = () =>
    Promise.all(
      [OWN_QUESTIONS, ["catalogue"], ["searches"], ["evaluation"], ["house"], ["readings"]].map((queryKey) =>
        client.invalidateQueries({ queryKey }),
      ),
    );
  const add = useMutation({
    mutationFn: (question: { name: string; text: string }) => send("/api/own-questions", "POST", question),
    onSuccess,
  });
  const remove = useMutation({
    mutationFn: (key: string) => send(`/api/own-questions/${key}`, "DELETE"),
    onSuccess,
  });
  return { questions, add, remove };
}

/** The labels of the fields that may already answer a question. */
export function useSimilarFields(text: string): Sentence[] {
  const { data } = useQuery({
    queryKey: ["similar", text],
    queryFn: () =>
      send<{ labels: Sentence[] }>(`/api/own-questions/similar?${new URLSearchParams({ text })}`),
    enabled: text.length > 4,
    staleTime: Infinity,
  });
  return data?.labels ?? [];
}
