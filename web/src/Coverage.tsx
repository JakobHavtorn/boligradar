import { useCoverage, type RegionCoverage } from "./collection";
import { sourceName } from "./format";
import { texts } from "./texts";

/** How many homes each index has in each region, so that a missing home is not taken for none. */
export function Coverage({ search }: { search: number }) {
  const { data: regions = [] } = useCoverage(search);
  // With one index there is nothing to compare.
  return regions
    .filter(({ indexes }) => indexes.length > 1)
    .map((region, at) => (
      <p className="coverage" key={`${at} ${region.region}`}>
        <b>{region.region}</b> {describe(region)}
      </p>
    ));
}

function describe({ homes, indexes }: RegionCoverage): string {
  const said = texts().list.collection;
  const isComplete = indexes.every((one) => one.is_complete);
  const parts = indexes.map(({ source, homes: shown, only_here: only, is_complete: isRead }) => {
    if (!isRead) return said.soFar(sourceName(source), shown);
    // A home can only be missing from an index that we have read.
    return `${sourceName(source)} ${shown}${isComplete ? said.onlyThere(only) : ""}`;
  });
  return `${said.forSale(homes)}${parts.join(", ")}`;
}
