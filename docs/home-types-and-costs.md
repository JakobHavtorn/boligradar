# Home types and costs

Each type of home has its own loan and costs, and the page of a home shows every part of its monthly cost.

A search has houses and terraced houses until you choose other types: apartments, holiday homes, cooperative homes (andelsboliger) or plots. Boligradar then collects them too. Each type has its own loan and costs:

- **Apartment:** we do not know the loan of the association (fælleslån), so ask the agent.
- **Holiday home:** a mortgage covers at most 75%. We cannot estimate the heating, so the monthly cost says "at least" until you untick "Count heating".
- **Cooperative home:** the whole loan is a bank loan. The price per m² uses the technical price, which includes your part of the debt of the association.
- **Plot:** a mortgage covers at most 40%. The monthly cost says "at least", because it has no house.

The loan types, the interest-only years and the budget stand in [the specification](../SPEC.md#costs-and-budget).

## Heating cost

The monthly cost has heating and hot water in it. Boligradar takes the kind of heating from the building register, the living area, and what homes with the same energy label really use. Without a label it uses the build year, and the page says so. The prices are averages of the country, and `settings.toml` has them with their sources. Enter the price of your own district heating company there for a better estimate.

A search can leave out heating: untick "Count heating" in its budget. A search from before heating existed starts without it, so that its budget still means the same.

## Public valuation and owner cost

The page of a home shows its public valuation. When no listing states the owner cost (ejerudgift) of a house, Boligradar estimates it from the taxes, the insurance and other fixed costs. The page and the lists mark it as an estimate. When a listing states an owner cost that is far from the estimate, the page says so. An apartment gets no estimate, because the fee of its association is unknown.
