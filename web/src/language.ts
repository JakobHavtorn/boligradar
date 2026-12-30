import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useEffect } from "react";

import { send } from "./api";

/** The language of the page, and of all that a model writes for it. Numbers keep the Danish format in both. */
export type Language = "en" | "da";

export const LANGUAGES: Language[] = ["en", "da"];

const KEY = "boligradar:language";
const QUERY = ["language"];

/** The language of the browser when it is Danish or English, and English otherwise. */
export function browserLanguage(): Language {
  for (const one of navigator.languages) {
    const code = one.toLowerCase().slice(0, 2);
    if (code === "da" || code === "en") return code;
  }
  return "en";
}

/** The last language that the page knew, so that a new start shows no other language for a moment. */
function lastKnown(): Language | null {
  const stored = localStorage.getItem(KEY);
  return stored === "en" || stored === "da" ? stored : null;
}

let current: Language = lastKnown() ?? browserLanguage();

/** The language that the page shows now. The page renders again from the start when it changes. */
export const currentLanguage = () => current;

/**
 * Makes `language` the one that `texts()`, dates and lists use. Only the root of the page calls it, before
 * it renders the rest. It is safe to call it again with the same language.
 */
export function showLanguage(language: Language) {
  current = language;
}

const useStored = () =>
  useQuery({
    queryKey: QUERY,
    queryFn: () => send<{ code: Language | null }>("/api/language"),
    staleTime: Infinity,
  });

/**
 * The chosen language. The server holds it, because a model also writes in it when no page is open.
 * Until the user chooses, it is the language of the browser.
 */
export function useLanguage(): Language {
  const { data } = useStored();
  return data?.code ?? lastKnown() ?? browserLanguage();
}

/** Tells a server without a language the one that the page shows, so that a model writes in it too. */
export function useKeptLanguage() {
  const { data } = useStored();
  const { mutate } = useChooseLanguage();
  const isMissing = data?.code === null;
  useEffect(() => {
    if (isMissing) mutate(lastKnown() ?? browserLanguage());
  }, [isMissing, mutate]);
}

export function useChooseLanguage() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (code: Language) => send<{ code: Language }>("/api/language", "PUT", { code }),
    onSuccess: (chosen) => {
      localStorage.setItem(KEY, chosen.code);
      client.setQueryData(QUERY, chosen);
    },
  });
}
