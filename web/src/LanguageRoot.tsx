import { Fragment, useEffect, type ReactNode } from "react";

import { showLanguage, useKeptLanguage, useLanguage } from "./language";

/**
 * Renders the page in the chosen language. A change renders it again from the start, so that every text,
 * date and list follows at once. The data of the server stays in the cache, so nothing loads again.
 */
export function LanguageRoot({ children }: { children: () => ReactNode }) {
  const language = useLanguage();
  useKeptLanguage();
  // Before the children render, so that they read their texts in this language.
  showLanguage(language);
  useEffect(() => {
    document.documentElement.lang = language;
  }, [language]);
  return <Fragment key={language}>{children()}</Fragment>;
}
