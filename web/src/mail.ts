/**
 * The link that opens an email in the user's own mail program. Boligradar sends nothing.
 *
 * `to` may be null: the mail program then opens the draft with no recipient, and the user writes one.
 */
export function mailto(to: string | null, subject: string, body: string): string {
  return `mailto:${to ?? ""}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`;
}
