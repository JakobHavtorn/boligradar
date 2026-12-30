import { Square, Volume2 } from "lucide-react";
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";

import type { Field } from "./api";
import type { Exchange } from "./ask";
import { speechOf, voiceFor } from "./speech";

const NONE: SpeechSynthesisVoice[] = [];
let known = NONE;
// The browser has one queue for the whole page. So an answer stops it only while its own words are in it.
let queued: SpeechSynthesisUtterance[] | undefined;

// The browser gives a new list for each question, and React needs the same one until something changes.
const voicesNow = () => {
  if (!("speechSynthesis" in window)) return NONE;
  const voices = window.speechSynthesis.getVoices();
  if (voices.length !== known.length || voices.some((voice, at) => voice !== known[at])) known = voices;
  return known;
};
const listen = (onChange: () => void) => {
  if (!("speechSynthesis" in window)) return () => undefined;
  window.speechSynthesis.addEventListener("voiceschanged", onChange);
  return () => {
    window.speechSynthesis.removeEventListener("voiceschanged", onChange);
  };
};

/** The voices of the browser. It can find them some time after the page opens. */
const useVoices = () => useSyncExternalStore(listen, voicesNow);

/** Reads an answer aloud with a voice on this computer. Without one for its language, there is no button. */
export function ReadAloud({ exchange, fields }: { exchange: Exchange; fields: Map<string, Field> }) {
  const voices = useVoices();
  // The browser forgets what it reads when nothing holds it, and then never says that it is done.
  const [reading, setReading] = useState<SpeechSynthesisUtterance[]>();
  const { language, passages } = useMemo(() => speechOf(exchange, fields), [exchange, fields]);

  useEffect(() => {
    if (!reading) return;
    const stop = () => {
      if (queued !== reading) return;
      queued = undefined;
      window.speechSynthesis.cancel();
    };
    window.addEventListener("pagehide", stop);
    return () => {
      window.removeEventListener("pagehide", stop);
      stop();
    };
  }, [reading]);

  const main = voiceFor(language, voices);
  if (!main || passages.length === 0) return null;
  const read = () => {
    window.speechSynthesis.cancel(); // Another answer, which then ends its own reading.
    const spoken = passages.map(({ text, language }) => {
      const words = new SpeechSynthesisUtterance(text);
      words.voice = voiceFor(language, voices) ?? main;
      words.lang = words.voice.lang;
      return words;
    });
    const done = () => {
      setReading((now) => (now === spoken ? undefined : now));
    };
    for (const words of spoken) words.onerror = done;
    const last = spoken.at(-1);
    if (last) last.onend = done;
    queued = spoken;
    setReading(spoken);
    for (const words of spoken) window.speechSynthesis.speak(words);
  };
  const isReading = reading !== undefined;
  return (
    <button
      aria-label={isReading ? "Stop reading" : "Read aloud"}
      title={isReading ? "Stop reading" : "Read aloud"}
      onClick={() => {
        if (isReading) setReading(undefined);
        else read();
      }}
    >
      {isReading ? <Square /> : <Volume2 />}
    </button>
  );
}

/** How to dictate a question, and what a computer without a voice needs. */
export function SpeechHelp() {
  const voices = useVoices();
  const missing = [voiceFor("en", voices) ? "" : "English", voiceFor("da", voices) ? "" : "Danish"].filter(
    Boolean,
  );
  return (
    <>
      {" "}
      To dictate, put the cursor in the field and use the dictation of the computer. On a Mac, its key stands
      in System Settings, Keyboard, Dictation.
      {"speechSynthesis" in window && missing.length > 0 && (
        <>
          {" "}
          This computer has no {missing.join(" or ")} voice, so an answer in that language has no button to
          read it aloud. On a Mac, search for “voice” in System Settings to add one.
        </>
      )}
    </>
  );
}
