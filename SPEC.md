# Boligradar: specification

Boligradar finds and compares homes for sale in Denmark. It supports any search: any area, home type, budget, set of places and set of wishes. The code holds nothing about a particular search.

Status: agreed design, December 2026. "Proposed" marks a suggestion that nobody has confirmed. "Verify" marks a fact to check before we build on it. The rest is decided.

## Scope

- **Users:** one household, on its own computer. The tool has no login and no hosting. It listens on localhost only.
- **Home types:** houses, terraced houses, apartments, holiday homes, plots and cooperative homes (andelsboliger). Every search can filter on type. The milestones add the types in steps.
- **Public:** code, this specification, tickets and invented test data.
- **Local only:** listings, saved real pages, searches, budget, places, assessments and keys. They live in a data folder outside the repository.
- **People:** the settings name the people in the household. Trips and alerts refer to these names. An assessment names its writer, who can also be somebody else.

## Terms

[`GLOSSARY.md`](GLOSSARY.md) defines the terms, each with its one Danish term.

## Principles

- Code collects, filters, calculates and ranks. The model reads text and photos.
- The model never supplies price, area, build year, distance, travel time or cost. Those come from data or code.
- An amount from a document shows only as a quote with its page. It never becomes part of a cost, unless the user confirms it.
- "Not stated" is a valid answer. The tool never treats it as "no".
- Every extracted fact carries evidence that code can check.
- All searches share listings and facts. Criteria, places, trips, budget, weights and assessments belong to one search.
- Extraction never sees the search criteria. The model reads a home once, and each search judges it separately. Only the assistant may see the search, because its answers belong to that search.
- The tool is useful without a model. Extraction adds detail.
- Every estimate is labelled as an estimate and shows its parts.

## Data flow

Work gets more expensive at each step, so each step handles fewer homes.

```mermaid
flowchart TD
    A["<b>Collect</b><br>listings from sources"] --> B["<b>Combine</b><br>listings into homes"]
    B --> C["<b>Filter</b><br>hard limits on known fields"]
    C --> D["<b>Enrich</b><br>public registers, travel times"]
    D --> E["<b>Rank</b><br>cost and score"]
    E --> F["<b>Extract</b><br>top homes, or on request"]
    F --> E
    E --> G["<b>Show</b><br>list, map, house page"]
```

| Tier | Work | Runs on |
|---|---|---|
| Cheap | Listing fields, mortgage, ownership costs | Every home in the regions |
| Moderate | Public registers, routing | Homes that pass the hard limits |
| Expensive | Extraction by the model | The unread homes with the highest best score in each search (default 20), and any home where the user clicks "Read this" |

Extraction picks by best score, not by score. An unread home has a low score because its unknown wishes count as 0, so picking by score would keep reading the same kind of home and never find the others. A home counts as unread until the model has read its current text, and only homes whose full text we have can be read.

The tool filters and ranks again when a later step adds data. It stores a dated snapshot of each listing, so price cuts, relistings and removals stay visible.

## Searches

The user creates, edits, copies and deletes searches on the web page. The local database holds them. Nothing needs to exist before the server starts. The user can export a search to a file and import it again.

```yaml
name: Example
regions:                     # one or more, each with a name
  - name: East Jutland
    municipalities: []
    postcodes: []
    drawing: null            # corners in longitude and latitude. `postcodes` then has all that it touches
home_types: [house, terraced_house]   # at least one
must: []                     # hard limits
wishes: []                   # weighted, add to the score
group_weights: {}            # home, costs, location, condition
red_flags: {}                # per flag: warn (default) or hide
budget: {}                   # see "Costs and budget"
travel: {}                   # see "Places and travel time"
alerts: []                   # see "Alerts"
```

- Changed limits, weights or budget re-rank the stored homes at once.
- A new region needs new collection. It runs in the background, and the page shows its progress.
- A drawn region keeps the drawing and the postcodes that it touches. The postcodes decide what to collect, and the drawing decides which homes are inside. A home whose place we do not know stays, with the mark "Place".
- The tool collects when the user presses a button. While it runs, it also collects each region whose last run is more than 6 hours old. It checks at three moments: when `serve` starts, when the page opens or its tab comes back, and about every 15 minutes by the clock of the wall, so that the first check after sleep comes soon. A check reads only the local database, and never starts a second collection beside one that runs. A source that failed waits for the user. A run that was not complete counts as a run, so it is tried again after 6 hours. An index that does not cover a region never makes it due.

### Limits and wishes

`must` and `wishes` use the same form, so any field can be either:

```yaml
must:
  - {field: price, op: "<=", value: 5000000, if_unknown: exclude}
  - {field: condition, op: not_in, value: [full_renovation], if_unknown: keep}
wishes:
  - {field: has_covered_parking, op: "=", value: true, weight: 2}
  - {field: living_area, ideal: 180, worst: 110, weight: 3}
  - {field: road_noise, ideal: 45, worst: 65, weight: 2}               # something to avoid
  - {field: plot_size, good: [600, 1000], weight: 2}                   # a good range
  - {field: shop_distance, ideal: 0.5, worst: 4, weight: 2}            # km to the nearest
```

- Fields come from one registry: listing data, register data, facts and calculated values. A new field becomes available for filters, scores, grouping and the page without special code.
- `if_unknown` is `keep`, `exclude` or `flag`. The default is `flag`: keep the home and say what is unknown.
- The values above are examples. A new search starts with no limits.
- A limit without a value is one that the user has not set yet. It rules nothing out.
- A search without a region covers every collected home.
- A search names its home types. A new type never joins a search by itself: older searches with an empty list get houses and terraced houses, which were all types then.
- The tool collects the types that the searches in an area ask for, and no others. A run remembers its types. Only these can be new or gone because of it.
- The export file is JSON with the same names as above.

### Score

Each wish gives a fulfilment from 0 to 1:

- A yes/no wish gives 1 when it holds, otherwise 0.
- A category wish gives each option its own part of the points, such as 1 for "Renovated", 0.6 for "Maintained" and 0 for "Dated".
- A number wish gives 1 at `ideal`, 0 at `worst`, and a straight line between them. `ideal` can be the lower number, for something to avoid.
- A range wish gives 1 inside `good`, and falls in a straight line to 0 at half the lower value and at double the upper value. When the range starts below zero, as with a percentage, the fall is as wide as the range instead. An optional `zero: [low, high]` in an exported search overrides these two points. The page shows only the two handles for `good`.
- The distance to the nearest place of each kind, such as a shop or a station, is an ordinary number field.

Wishes belong to four groups: **home**, **costs**, **location** and **condition**. The registry gives each field its group. The user weights the groups, and the wishes within each group. Without groups, a search with many wishes gives nearly every home a middle score.

An unknown wish counts as 0 until we know more:

```text
share       = group weight / sum(weights of groups with wishes)
              x wish weight / sum(wish weights in the group)
score       = sum(share x fulfilment), over known wishes
best score  = score + sum(share), over unknown wishes
group score = the same sum, over the wishes of one group
```

**Does not apply** is a third answer beside "known" and "unknown". An apartment has no plot of its own, and a house is on no floor. The registry says for each field which homes it applies to.

- **Limit:** it does not rule on such a home, so the home passes. The box says how many homes that are.
- **Wish:** it has no share for such a home, and the other wishes share all points. So an apartment can reach 100 without a plot.
- **Page:** it says "does not apply", and never "unknown". The home does not count as missing anything.
- **Sorting:** the home comes last, as with an unknown value.

A home without any wish that applies has no score.

The list sorts by score. The page also shows the best score, which is the score if every unknown wish holds, and the part from each wish. The user can sort by best score to find homes that are worth reading.

The prototype showed why. When unknown wishes were left out of the average, the two homes that we knew least about scored 100 and 99.

A home where every wish is unknown has no score. A search without wishes has no scores, and the user sorts by a field.

### Red flags

A red flag is a warning that good points elsewhere must not hide, such as flood risk or a serious remark in the condition report. It stands beside the score and never changes it.

- Each search sets a flag to `warn`, which is the default, or to `hide`.
- A flag has a source and a rule in code, such as road noise above 65 dB.
- When the source has not been checked or does not answer, the page says "not checked". It never shows that as "no risk".

### Feature catalogue

Candidate fields, by the milestone that can supply them. A field needs only a registry entry and its source. "Verify" means that we have not checked the source.

| Milestone | Home | Costs | Location | Condition | Red flags |
|---|---|---|---|---|---|
| 1 | Area, plot, rooms, floors, bathrooms, garage and carport area, own rating | Price, monthly cost, price per m², days on market, price cuts | | Build year, year of rebuilding or extension, energy label | |
| 2 | | Price per m² against similar homes nearby | | | |
| 3 | Basement, unused attic, share of the plot that is built on | Heating cost and type, earlier sales | Road, rail and aircraft noise, local plan, planned building nearby, lake, stream and protected nature on the plot and within 100 m | Roof material, preservation value | Flood, soil contamination, asbestos roof, heavy noise |
| 4 | | | Travel time, nearest shop, school, daycare, station, coast, lake, forest and park | | |
| 5 | Pond or stream on the plot that the map lacks, garage placement, home office, open kitchen, bedroom layout, utility room, everything on one floor, guest room, garden direction, privacy, view, daylight | | | Overall condition, finish, floors, age of roof, windows, kitchen and bathroom | Serious remarks in the condition report |

- Without a milestone yet: a safe route to school, sports clubs, room for solar panels, slope, high groundwater, radon, fibre, wind turbines and power lines. We have not checked a source for them.
- "Own rating" is the average of the newest rating of each person who assessed the home: 0 for no, 1 for maybe, 2 for yes.
- Garden direction comes from coordinates and text, so it is less certain than a register value.
- The user adds the condition report and the electrical report as PDF files. A grade counts only when the words of the page name it, or when the model sees its sign in a picture that the user allowed. The page of a home shows the state of the electrical installations from the graded findings of the report: "Risk of fire or shock", "Remarks" or "No remarks", or unknown without a fully read report.
- Code downloads no reports. The page of a home opens the page of the agent, and an email in Danish when that page states an address. The user may choose one folder to watch. The box for it holds `~/Downloads/boligradar-reports` until the user chooses another, and "Watch" makes that folder when it is not there; the server makes no folder other than the default. A "Select" button opens the folder window of the system (macOS: `osascript`, Linux: `zenity` or `kdialog`) and puts the chosen path in the box; without a picker program the button is not there, and the box still works. The window waits at most 5 minutes and comes to the front also under `autostart`. Code reads page 1 of each new PDF file there, and suggests the kind, the home by address or parcel, and the period. The tool never changes or deletes a file in the folder, and nothing goes to a model before the user adds the file to a home. An apartment and its common property have reports of their own. Of the reports of one kind and part, the one whose period starts last counts, also when the user adds a file on the page of a home. A report without a period that code can read counts from the day that it was added. A replaced report gives no warning and no answer.
- While the model is on, it reads the homes that fit the limits of the searches by itself. The home with the best possible score in any search comes first. It stops at a limit for each day, 50 homes at first, and a button allows as many again for that day. A search can leave its homes out. It reads several homes at the same time, up to a number that the settings hold and the page offers under "Model" (3 at first): while the model reads one home, the photos of another download. The parts of one home follow each other, and each source serves one home at a time, in turn, so the pause and the rules hold per source. A home that fails frees its place and does not stop the others.
- A home can always be read again with a button. The page says what is new since the last reading, and a changed input makes the reading old. The model reads all of the home again, so its answers can differ.
- While the model is on, it reads each document by itself, from the text only: what the user added first, and then the fetched local plans of homes for sale. Pictures of pages wait for a press. Homes with the same plan share one reading, when the same rules count for them.
- The user can also add the local plan, the energy label report and the papers of the association or the sale. An amount in them shows as a quote and changes no cost.

### Grouping and comparing

- Results group by region or by any field, such as number of floors or energy label. Homes with an unknown value form their own group, and so do homes to which the field does not apply.
- A number has at most 4 groups with round borders. The user can change the borders. They stand in the address of the page, and not in the search.
- Each group shows how many of its homes fit the limits, and the medians of the price per m², the price, the monthly cost, the living area, the plot and the days for sale. Each median names the number of homes that it is based on. With fewer than 3, the page does not show it. Median travel time follows in milestone 4.
- A home inside two regions counts in both groups, but appears once in an ungrouped list.
- The user can also pick 2 to 4 single homes and see them side by side. A row in which they differ stands out. An unknown value is never equal to anything. The page names no winner, because the score does that.

### The price beside other homes

Two fields say how far the price per m² of a home is above or below the median of other homes, in percent:

| Field | The other homes |
|---|---|
| Price beside similar homes | The same type, a living area within 25%, and within 2 km |
| Price beside the postcode | All of the same type in the postcode. Houses and terraced houses count as one type |

- With fewer than 5 other homes, the value is unknown, and the page says how many there are.
- The other homes are all homes for sale that a search asks for now, by type and area. They do not need to fit the search on the page. A stored home that no search asks for any more is never checked again, so it is left out. A home that may be the same one is left out too.
- These are asking prices, because we have no sold prices. The page says so. It makes a neutral statement, such as "9% below 14 similar homes nearby", and never calls a home cheap.
- `search/market.py` finds the other homes with a grid of 2 km cells, and remembers its answers until a home or a search changes.

## Costs and budget

### Budget

The user sets any combination of these:

```yaml
budget:
  cash: 600000               # what the household puts in
  max_loan: null
  max_monthly_cost: 22000    # the comparable total, see "Monthly cost"
  if_unknown: flag           # when the loan or the monthly cost is unknown
  loan: {}                   # type, term, interest-only years, interest rate, tax rate; defaults come from settings
```

- **One loan for each search.** To compare loans, copy the search.
- **Loan types:** fixed rate, F5, F3, F1, DESTR and CIBOR. CITA is not one of them: its reference rate became DESTR on 1 January 2026. CIBOR loans are still issued: Nykredit listed new Cibor6 series in December 2026.
- **Interest-only years (afdragsfrihed):** 0 to 10 at the start of the mortgage. Finans Danmark allows at most 10 years for a home all year and for a holiday home, and sets no share of the price for them ([Finans Danmark](https://finansdanmark.dk/gode-raad/forstaa-dit-realkreditlaan/laanegraenser-loebetider-og-afdragsfrihed), read on 31 December 2026). Longer periods exist only within 75% of the value, and the calculator does not have them. The bank loan always repays. The years must be fewer than the term, and the editor says so.
- **The payment of the interest-only years counts** for the limits and the score, because the household pays it first. The page of a home shows both payments and the year that the payment changes.
- **Not checked:** since 2018, a household with debt above four times its income and a loan above 60% of the value can get an interest-only period only with a rate that is fixed for at least five years. Boligradar does not know the income, so it cannot check this.

```text
loan = price + purchase costs - cash
```

A price limit is a hard limit under `must`, not part of the budget, so it exists in one place only.

Purchase costs are deed registration, loan costs, lawyer and buyer's survey. The settings file holds the rates and names their sources. The loan costs depend on the loan, so the tool solves for the loan. A mortgage covers a part of the price that depends on the type, 80% for most homes, and a bank loan covers the rest. The house page names the limit that rules out a home, and by how much.

### Monthly cost

| Part | Source | When it is missing |
|---|---|---|
| Loan payment after tax | `dk-mortgage-calculator` | Never missing when the price is known |
| Property value tax, land tax, insurance, association fees | The listing's owner cost (ejerudgift) | Estimate the parts, see below |
| Maintenance | Our model | Estimate |
| Heating and hot water | Kind of heating from BBR, living area, and the use of homes with the same energy label | Without a label: the build year. Without the kind of heating: unknown |

Limits, wishes and sorting use one **comparable total**:

- A search can leave heating out of the total, and the name of the total then says so: "without heating".
- If any other part is unknown for a home, its total is unknown. The page shows the sum of the known parts and lists what is missing.
- If the known parts alone are over the limit, the home is over the limit, whatever the unknown part is.

**Owner cost.** By law, an advertisement states the monthly ejerudgift ([BEK 1413 of 30/11/2023](https://www.retsinformation.dk/api/pdf/240540), § 17). It covers property value tax, land tax, property insurance and the owner's other fixed costs, including association fees without consumption (§ 12). When a listing gives it, we use it.

**The association of an apartment.** No agent that we read splits the owner cost, and none states a loan of the association (fælleslån) as a fact. So the page shows no amount for them, and says so beside the monthly cost:

- **Fee:** by law it is a part of the owner cost. The tool never adds it. When a source states the fee on its own, the page shows it as a part of the owner cost.
- **Loan:** the page always has a line about it. It says "not known", or quotes the sentences of the listing that write about it. A quote is no amount, so the total does not change.

When the owner cost is missing:

- **Taxes:** calculate from the public valuation and the municipality's land tax rate. The valuation is public through the Datafordeler. The actual bill is not known to be open, and it can include a discount that the buyer does not get. The national rates and the limit stand in `costs/owner_cost.py`, with their official source. They must be checked each year.
- **Insurance and other fixed costs:** typical amounts from the settings file. We know of no public register.

When the valuation is available, also compare the calculated tax with the listing's owner cost, and flag a large gap.

**Maintenance model.** A list of small components. Each takes known fields and returns a yearly amount and a reason:

```text
base rate per m² for the home type
+ addition for age
+ addition for an old roof, kitchen, bathroom or heating system   (when the year is known)
```

- The rates live in a settings file that the user can edit.
- A new variable is a new component. No other code changes.
- An apartment uses a lower base rate, for the inside only, because the association pays for the building. Its age adds nothing. The rate is the one that [Bolius](https://www.bolius.dk/hvad-kan-bedst-betale-sig-eje-leje-eller-andel-94674) used in 2022: 59.25 kr. per m² per year.
- The house page shows every line.

### The mortgage calculator

`dk-mortgage-calculator` stays a separate repository. Boligradar imports it as a Python library, pinned to a release tag, and calls `calculate()`. MCP is not needed for this.

- The payment before tax grows in step with the loan, so one call serves all homes. The tax value does not: above a yearly limit it is 8 points lower. Boligradar applies that limit for each home, with the calculator's constants, and a test compares the result with the calculator.
- The limit is 100,000 kr. for a couple and 50,000 kr. for one person. The settings choose, and "couple" is the default.
- Loan logic and live rates belong in the calculator. Its live rates are planned but not built, so until then the user enters the rates in the settings.
- **Rates:** each loan type has an interest rate, a bidrag, and a higher bidrag without repayment, in `[loan.rates.<type>]` in the settings. Each rate names its source and the date it was entered. A type that the settings leave out has an example rate, not a market rate, and the page labels it as an example. A new settings file has the examples behind `#`, so that they stay examples until the user enters rates. A search can change the interest rate of its own type. A new type drops the rate that the search entered. All rates come through `RateSource` in `costs/financing.py`, so that live rates of the calculator can plug in there. A settings file from before has one rate, and that rate counts for the type that the file names.
- **A short rate** (DESTR, CIBOR) is a reference rate plus the margin of the lender. The settings hold the sum, so the calculator gets it as the reference rate with a margin of 0.
- **After the interest-only years** the calculator gives the payment at the same bidrag. Boligradar lowers it to the bidrag with repayment. The debt is the same then, so the difference is exact.
- Ownership costs and purchase costs belong in Boligradar.
- A mortgage covers at most 80% of the price of a home, 75% of a holiday home for own use, and 40% of a plot without a building ([Finans Danmark](https://finansdanmark.dk/gode-raad/forstaa-dit-realkreditlaan/laanegraenser-loebetider-og-afdragsfrihed), read on 28 December 2026). The calculator knows the first two. Boligradar holds the third until the calculator has it.
- A share in a cooperative association (andelsbolig) cannot carry a mortgage of the buyer. The buyer takes a bank loan for all of it. "Holiday homes, cooperative homes and plots" has the rest.

### Holiday homes, cooperative homes and plots

| | Holiday home | Cooperative home | Plot |
|---|---|---|---|
| Loan | Mortgage up to 75%, then a bank loan | Bank loan only | Mortgage up to 40%, then a bank loan |
| Tax on the deed | As a house | None, because the buyer gets no deed. We found no source that says so in words, so the page asks the user to check it | As a house |
| Tax on the loan | As a house | [As a house: 1,825 kr. and 1.25%](https://skat.dk/erhverv/afgifter-paa-varer-og-ydelser-punktafgifter/nyhedsbrev-afgifter/tinglysningsafgift-ny-afgiftssats-pr-1-januar-2026) | As a house |
| Fixed cost per month | Owner cost | The fee to the association (boligydelse). It also pays the loans, the land tax and the outside upkeep of the association, and sometimes TV and internet | Owner cost |
| Property value tax | As a house | None | None, as there is no building |
| Maintenance estimate | As a house | The inside only, as an apartment | Does not apply |
| Heating estimate | Unknown, because it depends on how much the household uses the home | As an apartment | Does not apply |
| Fair price per m² | Price by living area | Technical price by living area | Price by the size of the plot, beside plots for the same use |

- **Technical price (teknisk pris):** the price of the share, plus its part of the association's debt, minus its part of the current assets ([BEK 1413](https://www.retsinformation.dk/api/pdf/240540), § 34). So the difference from the price is the net debt. The pages of home, Nybolig, EDC and LokalBolig state it. The loan covers the price only, because the fee pays for the debt.
- **A plot is not a home yet.** Its monthly cost has an unknown part, the house to build. So the total is "at least", and never looks cheaper than a finished home. The page also says that the price holds no soil test and no connection to water, sewer and power.
- **A cooperative home has a highest legal price**, and the buyer can be liable for a part of the debt of the association. The page lists both as questions for the agent.
- **All year:** a holiday home may be used freely from March to October, and only for weekends and short stays in winter ([Ældre Sagen](https://www.aeldresagen.dk/viden-og-raadgivning/vaerd-at-vide/b/bolig/ejerboliger/sommerhus)). Pensioners who have owned it for one year can normally live there all year. The page says so on each holiday home. A plot is for a holiday home or for a home all year, and each site marks which.

## Places and travel time

A search has a named list of places instead of one workplace. It shows total family travel time per week as a key number, and chooses between bike and car by distance, for example bike under 6 km. All of these are settings of a search.

### Fixed and automatic places

A place is either a fixed address or automatic, where the tool picks one for each home. Automatic can mean the closest, or the best within a travel time.

```yaml
places:
  work_a: {address: "..."}

  daycare:                     # the closest
    auto:
      category: daycare
      choose: closest

  school:                      # the best within 30 minutes
    auto:
      category: school
      choose: best
      rank_by: wellbeing
      within: {minutes: 30, mode: auto}

  other_school:                # the closest that is good enough
    auto:
      category: school
      choose: closest
      where:
        - {field: result_vs_reference, op: ">=", value: 0, if_unknown: exclude}
```

- **Categories:** daycare, kindergarten, school, grocery, station, park and so on. Each has its own fields for `where` and `rank_by`, in the same form as `must`.
- **choose:** `closest` or `best` (needs `rank_by` and `within`).
- **closest_to:** `home` by default. `route` picks the place that gives the lowest weekly time over all trips that use it, which may be a different daycare from the one nearest home. A home has one such place, not one for each trip.
- **The school of the district:** an automatic school can be the public school of the district of each home (`in_district`). The district for the youngest grades counts. Its name in GeoFA is matched to a school of the map within 15 km, apart from common words such as "skole". When we cannot match it, or the home has no known district, the trip is unknown.
- **Order:** apply `where`, then `within`, then `choose`. Ties go to the shortest travel time.
- **No match:** say so and leave the trip out as "unknown". Don't quietly use a place outside the limits.
- **Missing figures:** never count as a bad rating. With `best`, places without figures are listed separately.
- **Show the choice:** the house page shows the chosen place, why it was chosen and the next two options. The user can pin another one for that home.
- **Speed:** try places in the order of the straight line, and stop when the next straight line is longer than the best route. For `route`, the order is that of the detour in a straight line.

What ratings mean:

- There is no single official rating. `rank_by` is always a named figure with its source and year, such as wellbeing, results against the socioeconomic reference, or children per adult.
- Small differences are often noise. Treat nearly equal places as ties.
- The chosen place is not a guaranteed place. Daycare is allocated by the municipality, and a school outside the district depends on free space. Say this on the page.

### Trips

Store places and trips separately, because one stop is often on the way to another, such as daycare on the way to work. Counting home-daycare and home-work as separate trips would count part of the journey twice.

```yaml
travel:
  bike_max_km: 6             # example, set per search
  car_overhead_min: 5        # parking and walking, per car leg

places:
  work_a:  {address: "..."}
  work_b:  {address: "..."}
  daycare: {auto: {category: daycare, choose: closest}}

trips:
  - name: Drop-off and work
    people: [adult_a]
    stops: [home, daycare, work_a]
    times_per_week: 3
    mode: auto               # auto | bike | car | transit | walk
  - name: Work and home
    people: [adult_a]
    stops: [work_a, home]
    times_per_week: 3
    mode: auto
```

### Rules

- `auto` uses the bike if the **whole trip** by bike route is at most `bike_max_km`, otherwise the car. One mode per trip, since you can't switch from bike to car at daycare.
- Distance is the routed bike distance, not a straight line.
- A trip can override `mode` and `bike_max_km`.
- `transit` is public transport, with the walks to and from the stops. The trip has a time to arrive at its last stop, 08:00 by default. Each leg must arrive when the next leg leaves, and the minutes count the waits between lines. The times are those of one normal weekday in the timetables. When no line is faster, the trip is a walk, and the page says so.
- Weekly time = sum over trips of minutes x times per week x number of people. This is person-minutes: two adults travelling together count twice.
- A return journey is its own trip.
- Also show the time for the mode that was not chosen. A home at 6.1 km should not look very different from one at 5.9 km without the reason being visible.

Automatic places can be used in trips like fixed ones. The trip is then calculated per home.

A search can have any number of people, places and trips, including none. Without trips, travel time is left out of the score.

When a search has several regions, trips use the same fixed places for all of them. To compare a move with new jobs, use one search per region.

## Facts extracted by the model

`facts.py` lists the facts, and `extraction/reading.py` asks for them and checks the answers. Each fact has a value, a list of evidence, and a confidence level. A piece of evidence is a quote of a text, a photo, or a finding of a report, and a fact can rest on several, in any mix. The quote must also name what the fact is about: "4 værelser" does not prove 4 bedrooms.

The schema describes homes in general, not what one search asks for. Facts that apply to some home types only, such as lift and floor for apartments, form groups for that type.

### One task reads the texts and the photos together

One model task reads the listing texts and the photos of a home together. Each fact says what it rests on, from any source. This replaces the old text task and photo task: there is no order between them, one label names one fact, and the evidence shows what each fact rests on.

- The inputs: the texts of all listings, each with an id such as `text:danbolig`; up to 40 photos; the findings of the home's documents, each with an id such as `finding:7`, with the kind of report, the page, the topic, the grade and the date; the known fields; and the corrections of the household. The reading of documents stays a task of its own, because a report can have up to 200 pages and arrives later.
- A local plan never gives findings to the reading: its rules say what may be built, not what the home is.
- A fact is judged without a report too. When a report is there, its findings add evidence, and a fact can change or become more certain. Each fact says which kinds of report can inform it. A condition report is an inspection by a professional, and the text of an agent sells the home, so a graded remark outweighs praise in a text.
- A report shows the home on its date. A roof that a text or a photo shows renewed after that date counts.
- When the sources disagree about a fact, the model states the conflict with the evidence on each side, and gives no value. Code chooses no side and checks the evidence of each side.
- The photos that the model did not get are named, and their absence is never a "no". A home is read again when its fingerprint changes: the prompt version, the texts, the photo addresses, the finding ids and the fact questions. A new report gives new findings, so the home is read again, without reading the report again.

### Fields first, then the model

Listing pages have plain fields for much of what we need. The model reads only what the fields do not say.

Garage and carport show where the line goes. A checked danbolig listing states "Garage 20 m²" and "Carport 34 m²" as fields. The fields do not say whether the garage is integrated, attached or freestanding. The listing text mentions neither, so only the photos can answer.

| Question | Read from |
|---|---|
| Is there a garage or carport, and how large? | Listing fields, or BBR |
| Closed or open? | The labels "garage" and "carport" suggest it. The model confirms from text or photos. |
| Integrated, attached or freestanding? | Text or photos |
| Number of cars, EV charger | Text or photos |

- Give the model the known fields as input, so it describes the garage that exists.
- When a field and the model disagree, show both.
- A fact that rests on a photo shows it as less certain than a quote. `measure` counts facts apart by the kind of evidence: text only, photos only, both, and with a finding.
- A photo shows how a room looks. The text shows how old it is. A room renewed at most five years ago is "New" unless a photo shows damage. The build year alone says nothing about a room renewed since.
- A fact from photos may also cite a quote of the text. Code checks the quote, as for a text fact, and leaves out a fact whose quote is not in the text.
- A picture of how the home could look proves nothing: a visualisation, an illustration, an example, or added furniture. We do not keep one whose caption says so. The model names the others, and code leaves out each fact that rests on one.
- What the photos do not show stays unknown. Only a few facts, such as a closed kitchen, can get a "no" from a photo.
- The answer has room for numbers, fixed words and quotes of the text only. So the model cannot describe a person: code drops a quote that is not in the text, and an id that names nothing.

### The state of the electrical installations

A fact of its own, `electrical_state`, says what the graded findings of the current electrical report state. No text and no photo can state it; code sets it from the findings, not the model.

- "Risk of fire or shock" when a finding has one of the most serious grades; "Remarks" when a finding asks to be examined or is unlawful; "No remarks" only when the model read every page of the report. A page that was not read keeps the fact unknown: unknown is not "no".
- Without a read electrical report the fact is unknown, and the page asks for the report. A search can have a limit or a wish on it, like on any fact.

### Garage and carport

- `covered_parking` is a list, because a home can have several garages and carports. A search counts the total area of each kind, and of both together.
- The listing's fields fill `CoveredParking` in `model.py` (kind and area). The model fills `ReadParking` in `model.py` (closed or open, cars, placement, EV charger). **Milestone 5 combines them:** one list, where each garage has its area from the fields and the rest from the model. It must decide how to match the two when a home has several.
- `enclosure`: closed (garage) or open (carport).
- `placement`: integrated (inside the house), attached (shares a wall) or freestanding.
- `has_covered_parking` is false only if a source says there is none. If no source mentions it, the value is null.

### Checking and retrying

1. Validate the reply against the schema.
2. Check that each text quote is in its source. The check ignores differences in case, whitespace, dashes and quotation marks.
3. For each rejected fact, send the model the failed quote and the three closest passages by edit distance, together with the source text. Do not send accepted facts again. They must not change.
4. The model gives a correct quote, corrects the value, or sets the fact to null.
5. Check again. After two retries, store the fact as null and mark it "unverified".
6. Store every attempt, so we can measure the rejection rate per field.

A real quote can still fail to support the value, and showing similar passages makes that more likely. So also:

- For numbers and years, check in code that the number, as a digit or a Danish word, is in the quote.
- For categories, measure accuracy on labelled listings.
- Give extra weight in the review to facts that passed only after a retry.

### Asking about a home

An assistant in a box at the bottom of each page answers questions about one home, or about all homes of a search. It uses the same model and harness as extraction, and it arrives in the same milestone.

- **Knows:** listing text and photos, all fields and facts, cost parts, register data, and the search with its budget and places.
- **Tools:** a small local MCP server with read-only tools, such as get a home, calculate the cost with other inputs, and find similar homes. Both harnesses can use it. The assistant gets no shell, file access or web access.
- **Numbers:** it never calculates. A question such as "what if we put in 200,000 kr. more?" calls the cost module, so the answer matches the page.
- **Evidence:** a statement about the listing carries a quote or a photo number. Code checks the quotes in the same way as for facts.
- **Many homes:** the same box answers questions about all homes of a search.
- **Subject:** the title of the box is the address of the home or the name of the search. A conversation never changes its subject. When the page shows something else, the box says so, and one press opens the conversation about the page.
- **All searches:** with two searches or more, the sidebar can open one conversation about the homes of all searches. Its tools take the search that they look in, and each home comes with its search. A score, a cost or a travel time belongs to one search, so a part that gives one without the name of that search gets a doubt. A home links to the search that its part names. The conversation stays when a search is deleted, and an answer that rests on that search is old. The switch for private data counts for all searches.
- **Form:** an answer reads as one text, with paragraphs, headings and lists. The model writes it as a list of parts, and each part names its form and what it rests on. So code can check each statement on its own.
- **Sources:** a small label with a name, such as "Listing" or "Costs", stands at the end of a statement. A press opens the quote and the link.
- **Doubt:** a statement in doubt has a mark, and each reason stands once below the answer. What the assistant says about itself needs no source, as long as it has no number and names no home.
- **Tables:** the assistant can put homes beside each other. It chooses the homes and the fields, and Boligradar fills in the values that the tools gave. About one home, it writes the cells itself, and each number is checked as in a text.
- **Next:** below the newest answer stand up to three questions to ask next. An answer can be copied for a mail, with its tables and with what is in doubt.
- **On the map:** the homes of an answer open on the map of the search, without the other homes. The address holds them, so the back button returns to all homes.
- **Unknown:** when the listing does not say, the assistant says so and offers to add the question to the list for the estate agent.
- **Saving:** the user can save an answer as a fact, if it passes the same check and answers a field in the schema.
- **Privacy:** the page says that questions go to the model provider. A switch leaves out budget and places.
- **Untrusted text:** a listing can contain instructions. The assistant treats them as text, and its tools can only read.

Conversations are stored per home and search, on the local computer.

### Running the model

One interface hides the harness:

```python
class Harness(Protocol):
    name: str
    def account(self) -> Account: ...            # who gets the data
    def models(self) -> tuple[str, ...]: ...     # what the user can choose

    def run(
        self,
        question: Question,                      # system prompt, prompt, schema, pictures and tools
        model: str,
        timeout: float = 120,
        report: Callable[[Event], None] = ignore,  # progress. It stops the run when it raises
    ) -> Reply: ...
```

- Start with Claude Code and opencode. Two harnesses prove that the interface is general. Direct model APIs come later, behind the same interface.
- The schema check, quote check and retries are the same for every harness.
- The user allows one account of one provider, which the page shows. When the program uses another account, the model is off again.
- The page lists the accounts on this computer: the usual sign-in of Claude Code, one for each folder `~/.claude-*` that it has used, and the providers of opencode that have a sign-in or a description. The user chooses one, with its models, and that choice counts in place of `settings.toml`. The free models of opencode without a sign-in are left out.
- The page can only choose an account and a model from that list, because the choice names a folder where a program runs.
- The program gets no keys and no addresses from the shell that starts Boligradar.
- Listing text is untrusted. Run extraction without tools, and treat instructions in a listing as text.
- Store harness, model, prompt version and schema version with each result.
- Claude Code: `claude -p --json-schema '...'`, with `stream-json` for input and output. The prompt and the images, as base64, go to standard input. Read `structured_output` of the last line, and check `is_error`. It accepts the nested schema that Pydantic generates. `--tools ""` takes away its own tools, and `--restricted` with `--strict-mcp-config` leaves only ours.
- opencode: it has no option for a schema, so validate the reply and retry. It needs a rule that denies all tools, its own configuration folder and a title.

## Listing sources

There is no open API for homes for sale in Denmark. We collect from the estate agents' own sites.

### Most large agents are indexes

On 25 December 2026 we checked what the large agents' sites show. Several show homes from other agents too:

| Source | Homes shown | Role |
|---|---|---|
| danbolig | 43,931 | Index and own listings |
| home | 40,479 | Index and own listings |
| EDC | 40,159 | Index and own listings |
| Estate | 27,035 houses | Probably index and own listings |
| Nybolig | 26,435 houses | Probably index and own listings |
| LokalBolig | 2,139 | Own listings only |
| Lokalt Liebhaveri, &Living, Lilienhoff, Bjørn & Byskov, Gravelstone, Nonbo & Eland | 11 to 617 each | Own listings only |
| RealMæglerne, Byens Bolig | Not counted | Own listings only |

For comparison, Boligsiden reported 40,628 homes. The totals may count sold homes or other types differently.

So one source gives a wide market view. Milestone 1 uses danbolig alone. Milestone 2 adds home as a second index, because one index cannot show what it misses, and its failure would stop all new homes. Its homes from other agents have basic fields only: address, price, area and a link, and from danbolig also rooms and energy label. home also gives the plot size and the coordinates. danbolig's search gives a plot size only for building plots for sale. For a house, the size of its plot is on the selling agent's page. The selling agent's own site has the rest.

What we saw:

- **danbolig** has a JSON search with free text, filters, polygon and paging. Its own listing pages add owner cost, build year, energy label, garage and carport area, coordinates, posting date and the full text.
- **EDC** has pages per home type and postcode, with the results as JSON in the page. Its own homes come first. Other agents' homes carry a case number that contains the selling agent's own number. We do not use these pages, because danbolig and home already showed all of EDC's own homes in a test of two postcodes.
- **EDC** also has a sitemap with the postcode, address and case number of each home that it sells itself. The case number has 8 digits, and danbolig and home write it unchanged. Its listing pages hold the facts as data in the scripts: owner cost, build year, year of rebuilding, plot size, floors, energy label, coordinates, days for sale, sold or not, and the full text. They do not show bathrooms, and we have not seen a row for a garage or carport.
- **home** has a page for each home type and municipality, and for each town, such as `/til-salg/villa/region-midtjylland/horsens-kommune/`. They show homes from all agents, 12 on each page, as JSON. No page takes a postcode. An entry from another agent has `isExternal`, a link through Boligsiden, and the same case number as in danbolig's index. A place without homes of a type answers 404.
- **home** also has a sitemap with address, postcode and case number in each link. Its listing pages hold all facts as JSON. The number that the JSON calls `bathrooms` is the number of toilets on the page, and bathrooms are not stated. The first 10 digits of danbolig's case number for a home from this agent are home's own case number.
- **Nybolig** has sitemaps per home type, with postcode, street and case number in each link. Its listing pages show owner cost, build year, year of rebuilding, plot size, energy label, coordinates, posting date and the full text. They do not show bathrooms, and we have not seen a row for a garage or carport. danbolig's case number holds Nybolig's in another order: `12340000567891234nyb` is `n8912340000567`.
- **LokalBolig** has one sitemap for all home types, with the case number in each link. Its listing pages hold all facts as JSON, also bathrooms, toilets, garage and carport. They state no year of rebuilding. The number in the indexes is its own case number, its office and `lok`: `12-X000345618012lok` is `12-X0003456`. Numbers such as `LL00001231234lok` have the same ending, but are not on LokalBolig's site. For a home in an association, the JSON can have the plot of the whole association. The page's own table then leaves the plot out, and so do we.
- **Estate** belongs to Nykredit, as Nybolig does, and its site has the same structure. It has the same sitemaps, the same facts and the same form of case number, with the ending `est`. So one parser reads both chains, and each chain states only what differs.
- **Agents on the system of Mindworking:** Lokalt Liebhaveri, &Living, Lilienhoff, Bjørn & Byskov, Gravelstone and Nonbo & Eland. Each page has the data of its home in a script (`caseData`), with the same names on all sites, so one reader covers them. The data has the owner cost, both years, bathrooms, toilets, the areas of garage and carport, and sold or not. A zero means not stated. An empty lift field does not mean "no lift". The sitemap has old cases too, and can miss a home that is for sale.
- The case numbers of these agents are in the indexes: `123400005671234and` is `12340000567` at &Living, and the four digits after it are the office. For Lokalt Liebhaveri, `LL00001231977lok` is `LL0000123`, and `LL4123(1977)` is `LL4123`.
- **Nybolig's case number has a second form** in the indexes: `0000567_891234` is `0000567`, and the six digits are the office. We have seen it for one home.
- **RealMæglerne** has no homes in its sitemap. The link of a page is the case number and the address, and the site answers 404 to any other link. So we make the link ourselves. The number is in the indexes: `12345678(123)` is `12345678`. Its page has one table with the facts and one with the costs. It does not state bathrooms, coordinates or a date, and we have not seen a page of a sold home.
- **Byens Bolig** has a sitemap with the address in each link, but its links do not have the case number of the indexes. So we find its homes by address. Its pages hold the facts as JSON, without bathrooms.
- **Rebuilt or extended:** danbolig, home, Nybolig, Estate, EDC and the agents on the system of Mindworking state one year for both, and LokalBolig states none. It does not say what was done, so it never lowers the maintenance estimate. A home without a year can still have been rebuilt.
- **Home types:** each site marks an ownership apartment and a cooperative home (andelsbolig) as different types. An apartment in a villa is a type of its own on most sites, and counts as an apartment here.

  | Site | Apartment | Cooperative home | Holiday home | Plot: all year, holiday | Floor and door | Lift |
  |---|---|---|---|---|---|---|
  | danbolig | `Lejlighed`, `Villalejlighed` | `Andelsbolig` | `Fritidsbolig` | `Helårsgrund`, `Fritidsgrund` | In the address, and a row "Etage" | Named under "Faciliteter" |
  | home | `Condo`, `VillaApartment` | `HousingCooperative`, in links `andelsbolig` | `AllotmentHut`, in links `fritidsbolig` | `AllYearRoundPlot`, `AllotmentPlot`, in links `helaarsgrund`, `fritidsgrund` | In `address.full` only: `address.floor` is empty for the ground floor | `hasElevator` |
  | Nybolig, Estate | `cases-condo.xml`, `cases-villaapartment.xml` | `cases-housingcooperative.xml` | `cases-vacationhousing.xml` | `cases-allyearroundplot.xml`, `cases-vacationplot.xml` | In the `name` of the data, and a row "Etage" | Not stated |
  | EDC | `ejerlejlighed`, `villalejlighed` | `andelsbolig` | `sommerhus` | `helaarsgrund`, `fritidsgrund` | In the address | "Elevator": yes or no |
  | LokalBolig | `Ejerlejlighed` | `Andelsbolig` | `Fritidshus` | `Helårsgrund`, `Fritidsgrund` | `floor` and `doorLocation` | A row "Elevator" when there is one |

- **Homes for rent:** danbolig's search also gives homes for rent, with the monthly rent as "MonthlyPayment" and no price. We leave them out.
- **A shared plot:** the sites give the plot of the whole building for an apartment. LokalBolig's page can also show that the plot of a terraced house belongs to an association. Then the plot does not apply to that home, whatever an index says.
- Links to other agents' homes go through Boligsiden. Do not follow them automatically. Find the home on the selling agent's site instead. These links can also fail for a person, so the home page offers a web search for the address first. The adapter of the selling agent replaces both with a direct link.

### One interface

Finding homes and reading pages are two jobs. A source does one of them, or both.

```python
class ListingIndex(Source, Protocol):       # danbolig, home
    def search(self, area: Area, home_types: set[HomeType]) -> Iterator[ListingRef]: ...

class PageReader(Source, Protocol):         # danbolig, home, and the agents in READERS
    reader_version: int
    def read(self, ref: ListingRef) -> ListingDetails | None: ...
```

- An `Area` is one postcode or one municipality. `app` turns the regions of all searches into areas, so sources know nothing about searches.
- An index that cannot be asked for one area raises `AreaNotCovered`. That area then has no complete run from it, and all other areas still work.
- `ListingRef` holds the basic fields from the result list. It also names the seller's own listing by source and ID, when the index tells.
- The source in that name is the reader of the page. So each index says how it writes the case numbers of a chain, and a reader knows only its own site.
- When the case number does not tell the seller's listing, `app` looks for the address on the sites of the agents that list their homes with one (`AddressFinder`). A match counts only when the page is not sold, and its price and living area are the same as in the index, because some sites still list homes that they sold. The case number comes first, because it is exact. Nybolig and Estate leave the house number out of their links, so only the case number finds their homes.
- `read` returns None when the site has no page for the home. That is not a failure, and the collection counts these homes.
- When the site of a reader fails, the run of the index is still complete. The page says which site was not read. When the index's own pages fail, the run fails.
- Parsers take text and return listings, without network access.

### Reading a page

Keep what we can read, and say what we could not. A reader returns facts and problems, so a tolerant reader never hides a broken one.

| Case | What the reader does |
|---|---|
| The page does not state a fact | The fact is unknown. No warning. |
| A part of the page looks changed | Keeps the other facts, and reports the part as a problem. A fact in that part keeps its earlier value. Without one, the page says "could not be read" |
| It is not a listing page, or we cannot tell which home it shows | Rejects the page |

- The page's own link tells which home it shows. Three rejected pages in a row stop the run.
- A page is read again when its listing changes, or when the reader has a new version. A new version reads each page once more, so give a reader one only when it can read more. Until then, every collection repeats the warning about a problem.
- A home that we cannot read in a result list is skipped and reported. It still counts as seen, so it never becomes "gone" for that reason. When we cannot tell which home it is, that run marks no home as "gone".
- When no home in a result list can be read, the run fails.
- Compare how often each fact is found, per source and over time. When a fact that most pages had disappears, the site has probably changed. This works for every fact, but it needs some history first.

### Combining listings into homes

The same home appears in many sources, so a home has many listings.

1. An index can name the seller's own listing, as danbolig does with its case numbers. Then the two are one home, without comparing addresses. The page must still show the right address, but one of the two can leave out the floor or the door.
   - The indexes write the case number of a selling agent in the same way. So two entries with one case number are one home, when their addresses can be the same. One index can leave out the floor that the other one gives.
2. Match on address ID when we have it. A plot without a house number matches on the case number only. Its street alone can name many plots, so an equal street is uncertain.
3. Until then, match on the normalised address: street, number, floor, door and postcode.
   - **A plot and a building never match**, also at one address. Some houses are for sale as a home and as a plot. Then the page flags them as a possible duplicate.
4. When a match is uncertain, keep the homes separate and flag them. A wrong merge hides a home. A duplicate only annoys. A match is uncertain when one address only says less, such as no floor, and the living areas can agree. It is also uncertain when one index shows two homes for sale at one address.
   - **An apartment needs floor and door.** Without them its address is uncertain, also when both sources write the same. With a floor and no door, the address register decides whether that is one dwelling. A register ID that belongs to the house number never matches two apartments.
   - **The building is enough for the map.** When the register does not have the dwelling, the tool asks for the house number. The page then says that it knows the building only.
   - **Nothing is moved.** The later home points at the first one, and the first one stands for both. Listings, assessments, notes and history stay with the home that they came with, and the page shows them together.
   - Each run decides again, so a corrected address ends a wrong match. The user can also take a match apart, and can take that back.
   - All assessments of both homes show, and the newest rating of each person counts.
   - A home that is for sale more than 30 days after a sale is a new home.
5. Keep each source's own values. The home shows the selling agent's value first, then the newest index value.
6. The index's entry can change while we cannot read the seller's page. Until we read it again, the index's values come first, so that a new price counts at once.
7. When sources disagree on price or area, show both. A price that differs between sources is not a changed price. A price has changed when a source changes its own.
8. A home is "sold" when an index or the seller's page says so. The home can come back when its entry in the index changes, because we then read the page again.
9. A home that an index still lists, but whose seller's site has had no page for in two complete runs in a row, carries the mark "Perhaps no longer for sale". The miss and its day stand on the listing of the index; a page that the site gives again ends them. The mark is no status: the home stays for sale, and its price history shows nothing. A seller that still lists the home itself, or whose page we have read, says that it is for sale, so such a home gets no mark. Each search chooses what to do with marked homes: show them with the mark, which is the default, show them, or hide them.

### Coverage

- For each region, the page counts the homes that each index shows, and those that only one of them shows. While an index has no complete run, the page says so and gives no difference.
- The page names the sources behind a search, so that missing homes are not mistaken for no homes.

### Rules for collecting

1. Look for a source's terms and record what we found and when. If we find none, we collect.
2. Read `robots.txt` on every run and follow it. There is one exception, for `dokument.plandata.dk`, which has the documents of local plans. Its `robots.txt` refuses all programs, so the source is off by default, and each user needs a permission to switch it on. We ask it for one plan at a time, with at least 10 seconds between two. The exception stands by name in `sources/polite.py`. Another one needs a permission too.
3. Send one request at a time per source, with a pause between them. The pause varies around 3 seconds: it comes from a normal distribution with a standard deviation of 0.5 seconds, between 1 and 5 seconds. Use a user agent with the repository URL. The pause and the one-at-a-time are per source, so the tool may work on several homes at once: a source serves one home at a time, in turn, while other sources serve other homes.
4. Stop on 403, 429 or a bot check. Do not work around it. Tell the user that the source is down.
5. Open only listings that are new or changed, and only in regions that a search uses.
6. A page that no longer looks as expected is reported. It never means "no homes". See "Reading a page".
7. A listing that disappears is "gone", not "sold", unless the page says "sold". A home is "gone" when no index that is switched on shows it any more. An index that is switched off has no say once another index has shown the home and then dropped it. A failed source, or one with far fewer homes than usual, never makes homes "gone".
8. Link to photos and listings. Do not republish them. The page of a home shows the photos from the site of the agent: the browser gets them when the user opens the home, and the tool keeps no copy for this.
9. Every source has an on/off switch in the settings. A source whose terms restrict automated use is off until the user switches it on. The first run after an index is switched on brings no news.

### Sources with restrictions

| Source | Restriction | Decision |
|---|---|---|
| EDC | Its [terms](https://www.edc.dk/om-edc/politikker/ansvarsfraskrivelse/) allow downloads for personal, non-commercial use. They prohibit text and data mining and automated analysis, and require a written agreement for use of the data by others. Read on 27 December 2026. | Read the listing pages of EDC's own homes. The source is off by default, and each user decides. The possible outcomes are a block or a complaint. |
| Boligsiden | `robots.txt` on the API host disallows everything, the terms forbid automated collection, and a request met a bot check. | Not built. The indexes above replace it. Boligsiden sells a data feed. |
| Boliga | The terms require written permission for automated access. | Not built. |
| Documents of local plans (`dokument.plandata.dk`) | `robots.txt` refuses all programs. | Get the adopted plans at the homes that fit a search. The source is off by default, and each user needs a permission. |
| Nybolig | `robots.txt` blocks search results with parameters. | Read the listing pages, and find them through the sitemaps. |

The legal position on collecting listings is unsettled in Denmark. An appeal court lifted a temporary ban in a rental-listing case in May 2026, but that was not a final ruling. Keep the volume low and the data private.

### Small agents

About 1,075 companies are registered as estate agents, and many share a website supplier. The indexes already show many of their homes with basic fields, so an adapter for a small agent only adds detail. Build these last:

1. **Generic adapter:** settings per site (sitemap, link pattern, change check), and structured data from the page.
2. **Platform adapter** for sites from the same supplier, such as Mindworking or C&B, if the generic one is not enough.
3. **Import button:** the user sends an open page to the tool from the browser. This also covers sources we do not collect from.

Some sitemaps give nearly every listing today's date, and some include sold homes. Compare content and read the status on the page.

## Public data

We build our own integrations in Python, directly against the official services.

| Integration | Gives | Service | Access |
|---|---|---|---|
| `addresses` | Address ID, coordinates, municipality | [Datafordeler](https://datafordeler.dk): DAR and DAGI | Free API key. It lasts 2 years, and an e-mail address is enough. |
| `property` | Property number (BFE), parcel, plot size | Datafordeler: DAR and MAT | Same key |
| `buildings` | Area, build year, use, heating, garages, outbuildings | Datafordeler: BBR | Same key |
| `valuation` | Public valuations and history | Datafordeler: VUR | Same key |
| `plans` | Local plans and proposals | Plandata.dk, WFS | Open |
| `soil` | Soil contamination on the plot and nearby | Danmarks Miljøportal (DKJord), WFS | Open |
| `nature` | Lakes, streams and other protected nature (§ 3) on the plot and within 100 m | Outline of the plot: Datafordeler (MAT). Nature: Danmarks Miljøportal (Danmarks Arealinformation), WFS | Same key for the outline |
| `open_water` | Lakes and streams on the plot and within 100 m, protected or not | Datafordeler: GeoDanmark (GEODKV). Protection: the source of `nature` | Same key |
| `noise` | Noise from roads, railways and airports | MiljøGIS, pictures of the map of 2022 (WMTS) | Open |
| `water` | Hollows that fill with rain, and areas that the municipality has marked for flooding or erosion | MiljøGIS and Plandata.dk, WFS | Open |
| `sales` | Earlier sales of the home | Datafordeler: EJF | Needs MitID Erhverv, OAuth and approval. Without it, the user enters sales by hand |
| `heritage` | Listed buildings, preservation value | FBB, WFS | Open |

Not built: energy labels (needs an agreement) and the land registry. OIS allows only single lookups by hand, so the tool links to it and sends it no request. Names and other details of private owners are never requested.

### Design

- One module per integration behind a shared interface:

  ```python
  class PublicRegister[Q, T](Protocol):
      name: str
      credit: str                      # shown wherever the data is shown
      def lookup(self, questions: Sequence[Q]) -> list[Found[T] | NotFound | Unavailable]: ...
  ```

- It takes many questions at once, because a service can answer them in one request.
- `NotFound` means the service answered that there is nothing. `Unavailable` means it didn't answer, or access is missing. The page must never show the second as the first.
- Shared code for the Datafordeler: key, queries, paging, retries with increasing pauses, and cache.
- Cache every answer with its date. Proposed: 30 days for buildings and valuations, 7 days for plans and environment, and a fresh lookup for homes someone follows.
- Look up only homes that match a search or are followed, not every listing.
- Keep the API key in a file of its own in the data folder. Never log it, including as part of a web address.
- Test each integration against saved replies. A separate test calls the real service for a few fixed addresses, so changes on their side are noticed.
- If register data and the listing disagree, such as on area, show both.

### The overlays of the map

The map overlays come from the same services as the registers for one home, and the aerial photos from Dataforsyningen. The terms, read on 2 January 2027:

| Overlay | Service | Access | Terms, read on 2 January 2027 |
|---|---|---|---|
| Noise | MiljøGIS, WMTS pictures of the map of 2022, `tilecache2-miljoegis.mim.dk/gwc/service/wmts` | Open | The map of Miljøstyrelsen. The grid: 256-pixel tiles, origin (120000, 6500000), levels L00–L15, 1638.4 metres per pixel at L00 — read from its capabilities. |
| Soil contamination | DKJord of Danmarks Miljøportal, WFS | Open | The register of the regions. |
| Flooding | MiljøGIS and Plandata.dk, WFS | Open | MiljøGIS of Miljøstyrelsen and the municipal plans of Plandata.dk, CC BY 4.0. |
| Protected nature | Danmarks Arealinformation of Danmarks Miljøportal, WFS | Open | The register of the municipalities. |
| Aerial photos | Dataforsyningen, WMTS `orto_foraar` at `https://api.dataforsyningen.dk/wmts/orto_foraar`, tile matrix set "View1", JPEG, the same tile grid as the noise map | Its own token of Dataforsyningen, which is not the key of Datafordeler: the two services have separate keys. Since 30 November 2026 a token lasts 14 days on a user account and up to 2 years under an organisation ([dataforsyningen.dk/help](https://dataforsyningen.dk/help)). | The photos of GeoDanmark are open with credit, CC BY 4.0 ([dataforsyningen.dk](https://dataforsyningen.dk/data/forrsbilleder-ortofoto-midlertidig)), so the tool keeps a copy on this computer. |

**Verify:** Dataforsyningen moved to a new platform on 30 November 2026, and its overview lists the orthophoto as WMS from the first quarter of 2027, while the `*_DAF` WMTS services close with Datafordeleren as their replacement. The WMTS endpoint above is the documented one, and the gateway answers everything without a token, so it could be checked only with a token. A token that the service does not accept leaves the map without aerial photos and no switch for them; check the endpoint again then.

### Build order

1. `addresses`, because everything else needs it, including matching the same home across sources (milestone 2).
2. `property` and `buildings`, and the heating estimate from them.
3. `plans`, `heritage`, `water`, `soil` and `noise`, which need only coordinates and no key.
4. `nature`, which needs the outline of the plot. `valuation`, for the tax estimate, and then `sales`.

### Known traps

Found while researching, to be confirmed against the official documentation before use:

- DAWA, the old address service, answered 401 in December 2026. Use DAR on Datafordeler instead. Many examples online still use DAWA.
- Datafordeler's GraphQL can't list its own fields in a question, but `https://graphql.datafordeler.dk/<register>/<version>/schema` gives them all with the key. The key works only in the link, so no log or error text may contain a link. It accepts an API key made for an "IT-system", and new keys take about 15 minutes to work.
- An apartment has its own property number, but its building belongs to the parent property.
- One address can have several buildings, and a garage often has no address. Find it through the plot.
- Skip buildings in BBR that are marked as historical or registered by mistake.
- Look up plans at the building's coordinates, not the address point by the road, and by exact point rather than a surrounding box, which also catches neighbouring plans.
- A map layer can hold lines instead of areas, as the high sea levels of MiljøGIS do. A home is never inside a line, so the answer is always "nothing". Check the shapes of a layer first.
- The service of Danmarks Miljøportal answers 400 to a detailed outline, because the question gets too long. Ask for the box around the plot, and compare the shapes here.
- The register of protected nature is a guide. A small pond, a ditch and nature that nobody registered are missing in it, so "none registered" never means "none".
- The stream table of GeoDanmark also has pipes ("Rørlagt") and lines through lakes ("Gennem sø"). Only "Almindelig" is an open stream.
- Nothing on a map can mean "no risk" or "not mapped here". Find out which before you show it.
- Danish services use the coordinate system EPSG:25832. Convert to WGS84 only for the map.
- An address search can return a neighbour or the same street in another town. Check street, number, floor, door and postcode, and flag anything that isn't exact.

## Other data sources

| Data | Source | Notes |
|---|---|---|
| Listings | See "Listing sources" | Start with danbolig. |
| Addresses, buildings, valuations, plans, environment | Own integrations | See "Public data". |
| Earlier sales | By hand from OIS, or the ownership register (EJF) | See "Public data". Sold prices of homes nearby are an open question. |
| Energy label | The listing | Agents must show it in advertisements. The official source needs an agreement. |
| Bike, car, walking | OpenStreetMap from Geofabrik, with the route planner Valhalla | Runs inside the program. Ask for single routes, because its matrix gives other times. |
| Public transport | The open GTFS file of Rejseplanen, `https://www.rejseplanen.info/labs/GTFS.zip`, with Valhalla | No key. The user downloads a newer file now and then, and the network is built again with it. No delays. |
| Shops, parks, playgrounds | OpenStreetMap | |
| Schools | Institution register (STIL) for addresses, Uddannelsesstatistik.dk for results | Show results against the socioeconomic reference, not only grades. |
| Daycare | Dagtilbudsregisteret (dagtilbudsregister.stil.dk), which has an export web service. Key figures from Dagtilbudsportalen | Free to use. Institution-level staffing figures cover municipal and self-governing daycare, not private. |
| School districts | [GeoFA](https://www.opendata.dk/andres-data/skoledistriktsdata), WFS `fkg:fkg.t_5710_born_skole_dis` at `https://geofa.geodanmark.dk/ows/fkg/fkg` | Each municipality keeps its own districts there, with the grades of each. The service reads no `cql_filter`, so we ask by a box and check the shape ourselves. Only districts of the type "Skole" with the status "Gældende / Vedtaget" count. CC BY 4.0, with the credit "@geodanmark" and a link to the [terms](https://www.geodanmark.dk/home/vejledninger/vilkaar-for-data-anvendelse/). The page of a home names the school of each district that holds it. |

## Alerts

Users can set up alerts for homes that come up for sale. There are no phone (push) alerts. Alerts arrive in milestone 7, because a computer that sleeps cannot send them reliably. Until then, the page marks what is new since the last visit.

An alert belongs to a search and uses its criteria, so there is nothing to define twice. A search can have several alerts, for example an instant one for the best matches and a daily summary of the rest.

```yaml
alerts:
  - name: Best matches
    events: [new_match, price_drop]
    min_best_score: 80       # optional; the score is low until the home is read
    when: instant            # instant | daily | weekly
    send_to: [adult_a]
  - name: Everything else
    events: [new_match, price_drop, back_on_market, gone]
    when: daily
    at: "07:30"
    send_to: [adult_a, adult_b]
```

### Events

| Event | Meaning |
|---|---|
| `new_match` | A home matches the search for the first time: newly listed, or changed so that it now matches |
| `price_drop` | The asking price fell. Optional minimum in per cent or kroner. |
| `back_on_market` | A home that was gone is listed again |
| `gone` | The listing has disappeared. Never called "sold" unless the page says so. |
| `open_house` | A new open house date, if the agent's page has one |

A home can also be **followed** on its own, regardless of searches. Then every change is sent, including changes in public data such as a new local plan proposal near the home.

### Rules

- One alert per home and event, even if two agents list it or it matches several searches. Name all the searches in the alert.
- Creating or changing a search sends nothing for homes already on the market. Show how many match now instead.
- Unknown values follow the search's `if_unknown`. When a home passes with something unknown, say so: "garage: not found".
- Don't wait for the model. Send an instant alert on listing data, travel time and score so far, and mark facts as "being read". If the facts later rule the home out, show it on the page without a second alert.
- Save the event first, then send it, and mark it as sent only when the mail server accepts it. Failed alerts are sent again.
- A source that fails, or suddenly returns far fewer homes, never triggers `gone`. Tell the user that the source is down.
- With more than five homes at once, send one summary.
- "Stop this alert" and "Not interested in this home" are links in the email.

### Contents

Address, price and price per m², area, rooms, score with the main reasons, weekly travel time, what is unknown, which agent, and a link to the house page and the listing.

### Speed

An alert can't be faster than the source is checked, and the page should state the interval. Proposed: check the result lists once an hour for regions with an instant alert, and once a day for the rest. Only new or changed listings are then opened. Lower the rate if a source asks for it.

### Channels

- **Email:** both instant alerts and summaries. Leave out budget, workplaces and other personal details.
- **In the page:** a list of all events, also those not sent, with new ones marked.

The tool must run all the time for alerts to work, on a computer that stays on.

## Architecture

Python, FastAPI, SQLite, React and MapLibre. `boligradar serve` starts everything on the local computer.

### Modules

```mermaid
flowchart TD
    web["web page"] --> app["app<br>API, jobs, storage"]
    app --> sources["sources<br>listing adapters"]
    app --> search["search<br>fields, limits, score"]
    app --> costs["costs<br>budget, ownership"]
    app --> registers["registers<br>public data"]
    app --> basemap["basemap<br>map file"]
    app --> extraction["extraction<br>harness, quote check"]
    app --> travel["travel<br>places, routes"]
    costs --> calc["dk-mortgage-calculator"]
```

- The modules never import `app` or each other. CI checks this. Shared types, such as `Home` and `Listing`, live in one small `model` module.
- `sources`, `registers` and `extraction` do not know about searches.
- Only `app` reads and writes the database.
- `app` has packages, and each one uses only those below it. CI checks this too:

  | Package | What it does |
  |---|---|
  | `web` | the routes of the API, by subject |
  | `demo` | invented homes, places and answers, beside `web` |
  | `assistant` | answers questions and prepares a viewing, with tools that read our data |
  | `home_page` | puts together what the page shows of homes |
  | `reading` | lets a model read texts, photos and documents |
  | `collecting` | gets homes from the sources, and looks up their places |
  | `judging` | works out which homes fit a search, beside `collecting` |
  | `storage` | the database, the files and the settings |

  The commands stand above them, in `app` itself.
- Only `app/work.py` starts threads in `app`. A job gives it a step, and it takes care of faults, so that no page waits forever.
- The page takes its types from the API. `npm run types` writes `web/src/server.ts` from the models of the server, and CI checks that the file is up to date.
- The API rejects a request with a foreign `Host` or `Origin` header. Without this, a website in the user's browser could read the budget from localhost.

### Backups

- The tool copies the database with SQLite, with the settings and the documents of the user: once a day after a change, and before each migration. Without a copy, no migration runs.
- A copy counts only when it is whole. It is written under another name, checked and then renamed.
- The user can go back to a copy. What was there is copied first, also when it is damaged.
- A second folder is off until the user names one. Keys are never in a copy.

### Why one repository, and what may leave it

Boligradar is one package, and `dk-mortgage-calculator` stays its own repository.

- **For:** the calculator has its own users, releases and MCP server, and one function joins the two.
- **Against:** a change to both needs two PRs and a new pinned commit.
- **Rejected, a monorepo:** it moves a working project and fixes package borders before we know them. Reconsider if most Boligradar changes also need calculator changes.
- **Rejected, many repositories:** parallel work would wait on releases.

Three modules could become separate tools: `registers`, the ownership part of `costs`, and `extraction`. Split one out when a second project needs it.

## Web page

A clickable prototype settled the design. It is on the branch `prototype/ui`, in `prototype/index.html`. It is throwaway code: use it as a reference, and do not copy it.

- **Map:** the main view. Homes coloured by score, regions drawn with a lasso, and the ranked list at the left of the map. When the map changes its width, it shows all homes again, unless the user moved it.
  - **The map is local.** The streets come from a file on this computer, and the page draws the letters itself. So the map works offline and needs no map service. A content security policy keeps the page local.
  - The file is Denmark, cut out of the daily world map of [Protomaps](https://docs.protomaps.com/basemaps/downloads), with data from OpenStreetMap. The user downloads it with a button on the page or with `boligradar download map`.
  - The borders of postcodes and municipalities come from Datafordeler. We simplify them, so they are for the map only and never decide whether a home is in a region.
  - **Overlays:** four overlays on top of the streets — noise, soil contamination, flooding and protected nature — and aerial photos in place of the drawn map. Each one is off until the user switches it on, and the map remembers the choice. A control with a switch per overlay says where the data comes from and its date, and works by keyboard. All of it shows through the overlay, in light and in dark mode.
    - The page stays local: the server fetches each tile or shape from the open service of the authority, keeps a copy in the data folder, and the page gets it from `/api/...`. The policy holds, an area seen before works offline, and the authority sees which area the server asks for. The page says so.
    - The rules for collecting are written for the sites of agents; the open services of the authorities are fetched together, as the map needs them, when the user switches an overlay on.
    - The shapes come for the visible area, in tiles of about 2.7 km, from a zoom where the map shows streets; the server asks again about once a week and keeps the answer for offline. The pictures arrive in EPSG:25832 on the tile grid of the Danish map services, so the server draws them again onto the Web Mercator grid of the page.
    - An overlay that cannot load says so, and never looks like "no risk here". An area outside an overlay is "not shown", never "nothing".
    - A press on registered contaminated land opens the report of DKJord. Without a working token for the aerial photos there is no switch for them. The terms of the services stand under "Public data".
- **Table:** all homes with their main fields, sorted and grouped on any field.
- **The page of a home:** the photos and the key facts come first. Then the parts stand under each other: the home, risks and rules, costs, neighbourhood, assessment, prepare a viewing, documents and sources. A list beside them has the same names, a short answer for each, and a mark on every part that the window shows. Each fact stands in one place, and values that differ stand there together. An explanation opens from a small sign. A warning, and what is unknown or not checked, always stays in view.
- **Look:** neutral greys with teal as the one accent, and the font Inter. Orange stands for warnings only. The page follows the light or dark scheme of the computer. Each colour stands once, at the top of `styles.css`. An icon stands alone only for send, stop, copy, read aloud, close, remove and the form of the chat box, and in the collapsed sidebar. Other common buttons have an icon and a word, and rare actions have words only.
- **The sidebar** stands at the left of every page. It holds the searches, the conversations with the model, "Activity", "Model", "Reports", "Keys" and "Keyboard". Collapsed, it shows icons, and two letters for a search. On hover and on keyboard focus it opens over the page, and nothing below it moves. The button at its top or the key `b` keeps it open, and then it takes its width from the page. On a phone it is a row on top.
  - **A conversation** shows there that the model answers, or that a new answer waits. A press opens it, and the next press makes it small. A conversation without a question does not stay. Each tab of the browser has its own conversations in the sidebar, and a reload keeps them. The server keeps the questions and answers.
- **The chat box** opens on the page, at the right. It is a part of the page: a click on the page leaves it open, and at most one is open. The page scrolls far enough to show all. One button turns it into a column beside the page, which gets narrower, and back. The column follows the page: another home brings its own conversation. In a narrow window, the box fills the window, and it gets small when the user follows a link of an answer.
- **Read aloud:** a button below an answer reads it aloud, only on a press, and the same button stops it. It takes only a voice that runs on this computer, so no web service gets the answer. A Danish quote gets a Danish voice, a table is read as rows, and a doubt is read too. Without a voice for the language of the answer, there is no button, and the help of the text field says how to add one. The chat box has no microphone, because the dictation of the computer types into its field.
- **Widths:** the user drags the edge of the sidebar, of the list and of the chat box, or moves it with the arrow keys. A double click brings back the first width. The browser keeps each width. The map keeps at least 240 pixels.
- **Compare:** groups side by side, such as regions, with their medians and best homes, or two to four picked homes side by side. The user picks homes in the list, in the table, on the map or on the page of a home. A bar counts them on every page, also when a limit hides them or they are sold. The address holds what stands side by side.
- **Search editor:** create, edit, copy, delete, export and import. It is closed when a search is set up, and one line sums up the search. When open, it fills the page except for the ranked list beside it, so the user sees the homes re-rank. The map is hidden meanwhile, and drawing a region goes to the map and back.
  - The sections stack at full width: "Budget", "Places and trips", limits ("Must have"), wishes ("Nice to have", by group) and red flags.
  - In "Places and trips", a fixed place gets its position from the official address register, after the user presses "Find", or from a click on the map. The way back is a trip of its own, and a button makes it.
  - Each limit and wish has its own box. All boxes share one grid and one style.
- **House page:** score with its groups and parts, red flags, cost parts, fields with their source, facts with their evidence, "Read this home", a small map with the home and the places, notes, questions for the agent, price history, register data with warnings and credits, routes, and links to all listings.
- **Assessments:** a home has any number of them. Each has the name of its writer, a date, and a rating, a text or both. One person can write several, such as one before and one after a viewing. Each has a random ID, so that two copies of the database can become one later.
- **Favourites and tags:** a star makes a home a favourite, and the user puts tags of their own on homes. Both belong to the home in all searches, stay when its listings are gone, and never change the score. The list, the table and the map can show only the homes with one tag.
- **New since last visit:** marks new homes and changed prices. It replaces alerts until milestone 7.
- **An app:** a browser can install the page, with a manifest and icons of our own, so it opens in its own window. The window has "Back" in the sidebar, and links to other sites open in the browser. A service worker stores only the page "Boligradar is not running". Each other page and each answer of the API comes from the server. `boligradar autostart on` starts the server when the user signs in, by a LaunchAgent on macOS or a systemd service on Linux, for that user only. It stops after 5 starts in 10 minutes, and a second start ends quietly when Boligradar runs already.

### Design rules

- **Known and unknown look different everywhere:** solid is known, hatched is unknown, a dashed underline is an estimate.
- **"Does not apply" looks like neither:** a dash in a table, and words elsewhere.
- **An unknown value says why, and claims no more than we know:**
  - "Not read yet": we have not read the listing's own page.
  - "Not found": we read the page's fact table, and the value was not there. The text or a photo can still show it.
  - "Needs owner cost": a calculated value names the facts that it lacks.
  - "Not rated": nobody in the household has rated the home.
  - "Could not be read": the part of the page that holds the value looks changed. This arrives with ticket `m2-01`.
- **Dense:** 14 px text and tight rows, on a desktop screen first. The layout must still work on a narrow screen.
- **One chart and one field per value:** the user drags a handle on the chart or types the number. There is no separate slider.
  - Bars show how the homes in the regions spread over the value.
  - For a limit, homes outside it are pale. For a wish, a line shows the points, and a darker bar means more points.
  - A value without a spread of homes, such as cash, has a plain line with a handle.
- **Symbols for repeated actions and marks,** such as remove and "read from text and photos". Each has a text label for screen readers.
- **Changes show at once:** the homes re-rank while the user drags a handle.
- **Keyboard first:** every action except drawing on the map works from the keyboard. Tab follows the fields, and skips the handles, because each has a field. Arrow keys step numbers and move through the homes. Focus never jumps when the page updates. `?` lists the shortcuts.
- **Language:** the user chooses English or Danish in the sidebar. Until then, the page takes the language of the browser, and English when it is neither, and tells it to the server, so that a model writes in it too. The page holds each text in both languages, and a change shows at once ([ADR 0001](docs/adr/0001-texts-in-two-languages.md)). Numbers keep the Danish format in both. New answers, viewings, suggestions and the remarks of a reading are in the chosen language. A text that the model wrote before keeps its language, a quote stays as in its source, and a question for the estate agent stays in Danish. Today the shell of the page is in both languages: the sidebar, dates, lists, the names of home types, limits and loans, the doubts of an answer, and what is read aloud. The other parts follow in m8-16 to m8-21.

## Existing projects

We build our own tool. No existing project is used as a dependency. These are for reference and inspiration.

The code of boligvagten (commit 956a151, October 2026) was read in December 2026, but not run. It has the MIT licence: keep the copyright notice with any code we copy.

### boligvagten: alerts

[boligvagten](https://github.com/arminpasalic/boligvagten) watches Danish housing sites and sends alerts. Python, standard library only, mostly rentals. Our "Alerts" section builds on its design.

Good patterns to copy:

- The first run records everything as already seen and sends nothing. The same happens after a search is changed.
- A home is marked as seen only when the alert has been delivered, so failed alerts are sent again.
- Unknown values pass the filters: better one alert too many than a missed home.
- If all sources fail, nothing is changed and it waits longer before the next try.
- A page that can be read but no longer looks as expected is reported as an error, not as "no homes".
- Parsers take text and return listings, without network access, and are tested against saved pages.
- State is written safely, with a backup.

Not to copy:

- Its only source for homes for sale is Boligsiden's internal API, which Boligsiden's terms rule out and which now meets a bot check.
- Checking every 30-60 seconds, and presenting itself as an ordinary browser. See "Rules for collecting".
- Automatic messages to landlords.

### For inspiration only

- [Fredy](https://github.com/orangecoding/fredy): mature, but covers many European countries and rentals. Look at the map, travel times and alert settings. The licence has added terms (no selling, attribution), so don't copy code.
- [boligmcp](https://github.com/flyngaa/boligmcp): looks up a Danish address in public registers. Not used, because we build our own integrations, see "Public data".
- [househunt](https://github.com/raczcsaba/househunt) (Budapest): reading many sites through settings.
- [flathunt](https://github.com/cemlyn007/flathunt) (London): facts extracted by an LLM.

Not found in any of them: trips with several stops and total family travel time, facts with checked quotes, choosing the best school within a time limit, and combining listings from several Danish agents.

## Milestones

Each milestone gives something usable, and adds its own part of the web page.

| # | Milestone | Adds | Home types |
|---|---|---|---|
| 1 | **Walking skeleton** | danbolig as index and detail source, searches, monthly cost, score, list, house page | Houses, terraced houses |
| 2 | **Map and more sources** | Map as the main view, lasso, compare view, small map on the house page, address IDs, combining listings, grouping, then home, EDC, Nybolig and Estate | + apartments |
| 3 | **Public registers** | Buildings, heating estimate, plans, flood risk, soil, noise, valuations, tax estimate, earlier sales | |
| 4 | **Travel and region comparison** | Routes on this computer, distances to shops, stations and nature, places and trips with their editor, weekly time, schools and daycare, regions side by side | |
| 5 | **Reading and assistant** | Claude Code and opencode, quote check, photos, condition reports and local plans, one combined list of garages and carports, an assistant for one home and for a search, a search in own words, help before a viewing, and about 30 labelled listings with accuracy per field | |
| 6 | **The remaining home types** | Loan, costs and fair price of each type, and what does not apply to it | + holiday homes, cooperative homes, plots |
| 7 | **Alerts** | Email alerts, followed homes, small agents | |
| 8 | **Automation and upkeep** | Backups, one page for all keys, collecting by itself while the tool runs, an app with its own window that starts by itself | |
| 9 | **The user's own marks** | Favourites and tags of the user's own, on every view, and a filter that shows them also when a limit hides them or they are gone | |
| 10 | **Financing** | More loan types, among them short variable rates, and interest-only periods, with a rate for each, so that the monthly cost follows the household's choice | |

Milestone 8 does not wait for milestone 7. Its tickets come first, because they protect the user's data and take away work by hand.

Milestones 1 to 4 need no model. Not now: price prediction, hosting, direct model APIs, and an MCP server for use outside the page.

## Tickets

Work is tracked in this repository, so several coding agents can work in parallel:

```text
SPEC.md
tickets/
└── m1-walking-skeleton/
    ├── PRD.md
    └── 01-<slug>.md
```

Each milestone gets its PRD and tickets when we reach it. `AGENTS.md` explains how to claim and finish a ticket.

## Open questions

| Question | Needed for |
|---|---|
| Which mail service sends alerts, and which computer stays on? | Milestone 7 |
| How does the household open the page on a phone or a second computer, without exposing budget and searches? | Later |
| Can we get sold prices for nearby homes? The ownership register has them, and needs MitID Erhverv. | Milestone 3, ticket 10 |
