import type { House, Surroundings } from "./api";
import { formatNumber } from "./format";
import { RegisterPart } from "./RegisterPart";

/** What the authorities say that the home is worth. */
export function ValuationSection({ house: { surroundings } }: { house: House }) {
  const { can_check: canCheck, has_own_property: hasOwnProperty, valuation } = surroundings;
  if (!hasOwnProperty) {
    return (
      <section>
        <h3>Public valuation</h3>
        <p>The association owns the land. So the home has no property number and no valuation of its own.</p>
      </section>
    );
  }
  return (
    <section>
      <RegisterPart title="Public valuation" answer={valuation} canCheck={canCheck}>
        {valuation?.found ? (
          <Valuation valuation={valuation.found} />
        ) : (
          <p>The register has no valuation of this home alone.</p>
        )}
      </RegisterPart>
    </section>
  );
}

type ValuationFound = NonNullable<NonNullable<Surroundings["valuation"]>["found"]>;

function Valuation({ valuation }: { valuation: ValuationFound }) {
  const { year, property_value, land_value, is_from_old_system, is_indexed } = valuation;
  return (
    <>
      <p>
        {`${formatNumber(property_value)} kr. in ${year}, of which the land is ${formatNumber(land_value)} kr.`}
      </p>
      {is_indexed && <p>It is an older valuation, moved to the prices of {year}.</p>}
      {is_from_old_system && (
        <p>
          It is from the system before the reform, so no tax comes from it. A new valuation is on its way.
        </p>
      )}
      <p>
        A preliminary valuation is not in this register. The{" "}
        <a href="https://www.vurderingsportalen.dk" target="_blank" rel="noreferrer">
          portal of the authorities
        </a>{" "}
        has it.
      </p>
    </>
  );
}
