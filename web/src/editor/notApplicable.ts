import type { Distribution } from "../api";

/** The homes that a limit or a wish does not judge, such as apartments and the size of a plot. */
export const doesNotApply = (distribution: Distribution | undefined) =>
  distribution?.not_applicable ? ` · does not apply to ${distribution.not_applicable}` : "";
