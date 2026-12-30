import { useMutation, useQueryClient } from "@tanstack/react-query";

import { send, sendFile } from "./api";

export interface Finding {
  about: string;
  quote: string;
  page: number;
  /** Whether the quote comes from a picture, so nothing proves it. */
  is_seen: boolean;
  /** `null` when the document states none that we can prove. */
  grade: { label: string; is_most_serious: boolean; is_seen: boolean } | null;
}

/** A document that the user added to a home, or that the tool fetched. */
export interface HomeDocument {
  id: number;
  kind: string;
  label: string;
  name: string;
  added: string;
  pages: number;
  /** Where the tool fetched it. `null` when the user added it. */
  url: string | null;
  has_grades: boolean;
  advice: "technical" | "legal";
  is_reading: boolean;
  pages_read: number;
  problem: string | null;
  /** The period in which a report is valid, as page 1 states it. */
  period_start: string | null;
  period_end: string | null;
  /** For the report of an apartment: the apartment itself, or the common property. */
  part: "home" | "common" | null;
  /** Whether a newer report of the same kind and part counts instead. */
  is_replaced: boolean;
  reading: {
    at: string;
    model: string;
    has_pictures: boolean;
    findings: Finding[];
    unread: { reason: "no_text" | "too_long" | "bad_reply"; pages: number[] }[];
    /** The pages with a finding that had no real quote. */
    unproven: number[];
  } | null;
}

/** The kinds that the user can add, with the Danish name on the paper. Some can give a warning. */
export const DOCUMENT_KINDS = [
  { kind: "condition", name: "Condition report", danish: "tilstandsrapport", warns: true },
  { kind: "electrical", name: "Electrical report", danish: "elinstallationsrapport", warns: true },
  { kind: "plan", name: "Local plan", danish: "lokalplan", warns: false },
  {
    kind: "association",
    name: "Papers of the association or the sale",
    danish: "regnskab, referat, vedtægter, prospekt",
    warns: false,
  },
  { kind: "energy", name: "Energy label report", danish: "energimærkningsrapport", warns: false },
] as const;

export const fileOf = (document: HomeDocument, page?: number) =>
  `/api/documents/${document.id}/file${page ? `#page=${page}` : ""}`;

export const pictureOf = (document: HomeDocument, page: number) =>
  `/api/documents/${document.id}/pages/${page}`;

/** Adds, reads and removes the documents of a home. The home follows. */
export function useDocuments(home: number) {
  const client = useQueryClient();
  const onSettled = () => {
    void client.invalidateQueries({ queryKey: ["house"] });
    void client.invalidateQueries({ queryKey: ["evaluation"] });
  };
  const add = useMutation({
    mutationFn: ({ kind, file }: { kind: string; file: File }) =>
      sendFile(`/api/homes/${home}/documents?${new URLSearchParams({ kind, name: file.name })}`, file),
    onSettled,
  });
  const read = useMutation({
    mutationFn: ({ id, hasPictures }: { id: number; hasPictures: boolean }) =>
      send(`/api/documents/${id}/reading`, "POST", { has_pictures: hasPictures }),
    onSettled,
  });
  const stop = useMutation({
    mutationFn: (id: number) => send(`/api/documents/${id}/reading`, "DELETE"),
    onSettled,
  });
  const remove = useMutation({
    mutationFn: (id: number) => send(`/api/documents/${id}`, "DELETE"),
    onSettled,
  });
  return { add, read, stop, remove };
}
