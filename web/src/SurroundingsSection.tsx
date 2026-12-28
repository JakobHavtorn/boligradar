import type { ReactNode } from "react";

import type { Checked, House, LocalPlan, Surroundings } from "./api";
import { formatDate, formatNumber } from "./format";

/** What the registers say about the place of a home: its plans, its protection, and water. */
export function SurroundingsSection({ house: { surroundings } }: { house: House }) {
  const { can_check, plans, heritage, water } = surroundings;
  if (!can_check) {
    return (
      <section>
        <h2>Plans and risks</h2>
        <p>Not checked, because the address register has not found this home.</p>
      </section>
    );
  }
  return (
    <section aria-labelledby="surroundings">
      <h2 id="surroundings">Plans and risks</h2>
      <Part title="Water" answer={water}>
        {water?.found && <Water water={water.found} />}
      </Part>
      <Part title="Local plans" answer={plans}>
        {plans?.found && <Plans plans={plans.found} />}
      </Part>
      <Part title="Protection" answer={heritage}>
        <p>{describeHeritage(heritage?.found ?? null)}</p>
      </Part>
    </section>
  );
}

/** One register, with its date and credit. Without an answer it says so, and nothing else. */
function Part({
  title,
  answer,
  children,
}: {
  title: string;
  answer: Checked<unknown> | null;
  children: ReactNode;
}) {
  return (
    <>
      <h3>{title}</h3>
      {answer ? (
        <>
          {children}
          <small>
            Read {formatDate(answer.looked_up)}. {answer.credit}
          </small>
        </>
      ) : (
        <p>Not checked yet.</p>
      )}
    </>
  );
}

type WaterFound = NonNullable<NonNullable<Surroundings["water"]>["found"]>;

const THREATS = { flood: "can be flooded", erosion: "can lose land to the sea" };

function Water({ water: { hollow, threats, municipality_has_marks } }: { water: WaterFound }) {
  return (
    <>
      <p>{describeThreats(threats, municipality_has_marks)}</p>
      <p>
        {hollow
          ? `In or beside a hollow, up to ${formatNumber(Math.round(hollow.depth * 100))} cm deep. ${formatNumber(hollow.rain)} mm of rain fills it.`
          : "Not in a hollow where rain collects."}{" "}
        The map of hollows does not know about drains and protection.
      </p>
    </>
  );
}

function describeThreats(threats: WaterFound["threats"], hasMarks: boolean): string {
  if (threats.length > 0) {
    return `The municipality has marked this place, because it ${threats.map((one) => THREATS[one]).join(" and ")}.`;
  }
  return hasMarks
    ? "The municipality has not marked this place for flooding or erosion."
    : "The municipality has not marked any place for flooding or erosion, so this tells nothing about the home.";
}

type PlansFound = NonNullable<NonNullable<Surroundings["plans"]>["found"]>;

function Plans({ plans: { adopted, proposed, nearby, near } }: { plans: PlansFound }) {
  return (
    <>
      {adopted.length === 0 && <p>No local plan holds for this place.</p>}
      <PlanList plans={adopted} />
      {proposed.length > 0 && <p>Proposed for this place:</p>}
      <PlanList plans={proposed} />
      <p>{nearby.length > 0 ? `Proposed within ${near} m:` : `No other proposal within ${near} m.`}</p>
      <PlanList plans={nearby} />
    </>
  );
}

function PlanList({ plans }: { plans: LocalPlan[] }) {
  if (plans.length === 0) return null;
  return (
    <ul className="plans">
      {plans.map((plan) => {
        const name = plan.number === plan.name ? plan.name : `${plan.number} ${plan.name}`;
        return (
          <li key={`${plan.number} ${plan.name}`}>
            {plan.url ? (
              <a href={plan.url} target="_blank" rel="noreferrer">
                {name}
              </a>
            ) : (
              name
            )}
            <small> {describePlan(plan)}</small>
          </li>
        );
      })}
    </ul>
  );
}

function describePlan({ use, since, until }: LocalPlan): string {
  const hearing = until && `hearing until ${formatDate(until)}`;
  return [use, hearing ?? (since && `from ${formatDate(since)}`)].filter(Boolean).join(", ");
}

function describeHeritage(found: { is_listed: boolean; preservation_value: number | null } | null): string {
  if (!found) return "The register has no building with this address.";
  const value =
    found.preservation_value === null
      ? "It has no preservation value in the register."
      : `Its preservation value is ${found.preservation_value}, where 1 is the highest and 9 the lowest.`;
  return `The building is ${found.is_listed ? "listed (fredet)" : "not listed (fredet)"}. ${value}`;
}
