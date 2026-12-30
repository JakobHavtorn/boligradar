import { LANGUAGES, useChooseLanguage, useLanguage } from "./language";
import { texts } from "./texts";

/** English or Danish, for the page and for all that a model writes. It changes the page at once. */
export function LanguageChoice() {
  const language = useLanguage();
  const choose = useChooseLanguage();
  const said = texts().language;
  return (
    <label className="language-choice">
      <span className="visually-hidden">{said.label}</span>
      <select
        value={language}
        disabled={choose.isPending}
        onChange={(event) => {
          const chosen = LANGUAGES.find((one) => one === event.target.value);
          if (chosen) choose.mutate(chosen);
        }}
      >
        {LANGUAGES.map((one) => (
          <option key={one} value={one} lang={one}>
            {said.names[one]}
          </option>
        ))}
      </select>
    </label>
  );
}
