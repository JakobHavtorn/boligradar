import type { House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";
import { texts } from "./texts";

/** What the authorities say that the home is worth. */
export function ValuationSection({ house: { surroundings } }: { house: House }) {
  const { can_check: canCheck, has_own_property: hasOwnProperty, valuation } = surroundings;
  const words = texts().home.valuation;
  if (!hasOwnProperty) {
    return (
      <section>
        <h3>{words.title}</h3>
        <p>{words.associationLand}</p>
      </section>
    );
  }
  return (
    <section>
      <RegisterPart title={words.title} answer={valuation} canCheck={canCheck}>
        {valuation?.found ? <Valuation valuation={valuation.found} /> : <p>{words.none}</p>}
      </RegisterPart>
    </section>
  );
}

type ValuationFound = NonNullable<NonNullable<Surroundings["valuation"]>["found"]>;

function Valuation({ valuation }: { valuation: ValuationFound }) {
  const { year, property_value, land_value, is_from_old_system, is_indexed } = valuation;
  const words = texts().home.valuation;
  return (
    <>
      <p>{words.of(formatNumber(property_value), String(year), formatNumber(land_value))}</p>
      {is_indexed && <p>{words.indexed(String(year))}</p>}
      {is_from_old_system && <p>{words.oldSystem}</p>}
      <p>
        {words.preliminary}{" "}
        <a href="https://www.vurderingsportalen.dk" target="_blank" rel="noreferrer">
          {words.portal}
        </a>
      </p>
    </>
  );
}
