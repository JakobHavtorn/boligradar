import type { Distribution } from "../api";
import { texts } from "../texts";

/** Says how many homes a limit or a wish does not judge, such as apartments by the size of a plot. */
export const doesNotApply = (distribution: Distribution | undefined) =>
  distribution?.not_applicable ? texts().editor.doesNotApplyTo(distribution.not_applicable) : null;
