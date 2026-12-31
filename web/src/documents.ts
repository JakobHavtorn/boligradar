import { useMutation, useQueryClient } from "@tanstack/react-query";

import { send, sendFile } from "./api";
import type { DocumentView, FindingView } from "./server";

export type Finding = FindingView;

/** A document that the user added to a home, or that the tool fetched. */
export type HomeDocument = DocumentView;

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
