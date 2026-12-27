import type { Distribution } from "../api";

/** Says how many homes a limit or a wish does not judge, such as apartments by the size of a plot. */
export const doesNotApply = (distribution: Distribution | undefined) =>
  distribution?.not_applicable ? `does not apply to ${distribution.not_applicable}` : null;
