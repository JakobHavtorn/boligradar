# Home search: specification

A tool for finding and comparing homes for sale in Denmark. It supports any search: any area, home type, budget, set of places and set of wishes. Nothing about a particular search is built into the code.

Status: draft for further work in Claude Code. "Decided" comes from the planning chat. "Proposed" is a suggestion nobody has confirmed. "Open" needs an answer.

## Existing projects

Decided: build our own tool for homes for sale in Denmark. No existing project is used as a dependency. These are for reference and inspiration.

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

- Its only source for homes for sale is Boligsiden's internal API, which Boligsiden's terms rule out.
- Checking every 30-60 seconds, and presenting itself as an ordinary browser. See "How to collect".
- Automatic messages to landlords.

### For inspiration only

- [Fredy](https://github.com/orangecoding/fredy): mature, but covers many European countries and rentals. Look at the map, travel times and alert settings. The licence has added terms (no selling, attribution), so don't copy code.
- [boligmcp](https://github.com/flyngaa/boligmcp): looks up a Danish address in public registers. Decided: not used. We build our own integrations, see "Public data".
- [househunt](https://github.com/raczcsaba/househunt) (Budapest): reading many sites through settings.
- [flathunt](https://github.com/cemlyn007/flathunt) (London): facts extracted by an LLM.

Not found in any of them: trips with several stops and total family travel time, facts with checked quotes, choosing the best school within a time limit, and coverage of Danish agents.

## Principles

- Code collects, filters, calculates and ranks. Claude reads text and photos and answers questions.
- Claude never supplies price, area, build year, distance, travel time or cost. Those come from data or code. The one exception is under "Many agents without many adapters".
- "Not stated" is a valid answer and is never treated as "no".
- Every fact Claude extracts carries evidence that code can check.
- Listings and facts are shared by all searches. Criteria, places, trips, budget, weights and ratings belong to one search.
- Extraction never sees the search criteria. A home is read once and judged separately by each search, so changing a search needs no new Claude calls.

## Data flow

1. **Collect** listings on a schedule and store a dated snapshot of each, so price cuts, relistings and removals are visible.
2. **Enrich** with building data, valuations, nearby sales, schools, shops and travel times.
3. **Extract** facts from the listing and reports with Claude, then check the quotes.
4. **Filter and rank** with hard limits first, then a weighted score that shows its parts.
5. **Show** on a map, in a list, on a house page and in a comparison.
6. **Alert** when something new or changed matters to a search.

## Searches

Decided: the tool supports any search, not one specific search.

Proposed: a search is saved data, created and edited in the web page. Several can exist side by side, and one can be copied as the start of another.

```yaml
name: Example
area:                        # any combination
  postcodes: []
  municipalities: []
  polygons: []               # drawn on the map
  max_travel: []             # e.g. {place: work_a, mode: bike, minutes: 30}
home_types: []               # empty = all
must: []                     # hard limits
wishes: []                   # weighted, add to the score
budget: {}                   # equity, income, debt, loan assumptions
travel: {}                   # see "Places and travel time"
alerts: []                   # see "Alerts"
```

`must` and `wishes` use the same form, so any field can be either:

```yaml
must:
  - {field: price, op: "<=", value: 5000000, if_unknown: exclude}
  - {field: condition, op: not_in, value: [full_renovation], if_unknown: keep}
wishes:
  - {field: has_covered_parking, op: "=", value: true, weight: 2}
```

- Fields come from one registry covering listing data, enrichment, extracted facts and calculated values. A new field becomes available for filters, scores and the page without special code.
- `if_unknown` says what happens when the value is missing: keep, exclude or keep and flag. Proposed default: keep and flag.
- The values above are examples, not defaults. A new search starts with no limits.
- Budget details are personal. Keep them in the local database, never in the repository.

Open: whether searches belong to one user or can be shared, and which home types to support first.

## Alerts

Decided: users can set up alerts for homes that come up for sale. No phone (push) alerts.

An alert belongs to a search and uses its criteria, so there is nothing to define twice. A search can have several alerts, for example an instant one for the best matches and a daily summary of the rest.

```yaml
alerts:
  - name: Best matches
    events: [new_match, price_drop]
    min_score: 80            # optional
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
- Unknown values follow the search's `if_unknown`. When a home passes with something unknown, say so: "garage: not stated".
- Don't wait for Claude. Send an instant alert on listing data, travel time and score so far, and mark facts as "being read". If the facts later rule the home out, show it on the page without a second alert.
- Save the event first, then send it, and mark it as sent only when the mail server accepts it. Failed alerts are sent again.
- A source that fails, or suddenly returns far fewer homes, never triggers `gone`. Tell the user that the source is down.
- With more than five homes at once, send one summary.
- "Stop this alert" and "Not interested in this home" are links in the email.

### Contents

Address, price and price per m², area, rooms, score with the main reasons, weekly travel time, what is unknown, which agent, and a link to the house page and the listing.

### Speed

An alert can't be faster than the source is checked, and the page should state the interval. Proposed: check the sitemap once an hour for agents with an instant alert in their area, and once a day for the rest. A sitemap is one small file, and only new or changed listings are then opened. Lower the rate if an agent asks for it. Where the sitemap dates can't be trusted, new homes are still found quickly from new links, but price changes may take a few days to notice.

### Channels

- **Email:** both instant alerts and summaries. Leave out budget, workplaces and other personal details.
- **In the page:** a list of all events, also those not sent, with new ones marked.

The tool must run all the time for alerts to work, on a small server or a computer that stays on.

Open: which mail service sends the emails, and where the tool runs.

## Places and travel time

Decided: a named list of places instead of one workplace, total family travel time per week as a key number, and a choice between bike and car by distance, for example bike under 6 km. All of these are settings of a search.

### Fixed and automatic places

Decided: a place is either a fixed address or automatic, where the tool picks one for each home. Automatic can mean the closest, or the best within a travel time.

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
- **choose:** `closest`, `best` (needs `rank_by` and `within`) or, for schools, `district` (the school the address belongs to).
- **closest_to:** `home` by default. `route` picks the place that adds the least time to the trip it is part of, which may be a different daycare from the one nearest home.
- **Order:** apply `where`, then `within`, then `choose`. Ties go to the shortest travel time.
- **No match:** say so and leave the trip out as "unknown". Don't quietly use a place outside the limits.
- **Missing figures:** never count as a bad rating. With `best`, places without figures are listed separately.
- **Show the choice:** the house page shows the chosen place, why it was chosen and the next two options. The user can pin another one for that home.
- **Speed:** shortlist by straight-line distance, then calculate routes only for the shortlist. For a time limit, the shortlist radius must be wide enough not to miss any place that is reachable in time.

What ratings mean:

- There is no single official rating. `rank_by` is always a named figure with its source and year, such as wellbeing, results against the socioeconomic reference, or children per adult.
- Small differences are often noise. Treat nearly equal places as ties.
- The chosen place is not a guaranteed place. Daycare is allocated by the municipality, and a school outside the district depends on free space. Say this on the page.

### Trips

Proposed: store places and trips separately, because one stop is often on the way to another, such as daycare on the way to work. Counting home-daycare and home-work as separate trips would count part of the journey twice.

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
- Weekly time = sum over trips of minutes x times per week x number of people. This is person-minutes: two adults travelling together count twice.
- A return journey is its own trip.
- Also show the time for the mode that was not chosen. A home at 6.1 km should not look very different from one at 5.9 km without the reason being visible.

Automatic places can be used in trips like fixed ones. The trip is then calculated per home.

A search can have any number of people, places and trips, including none. Without trips, travel time is left out of the score.

Open: one shared distance limit or one per person, whether winter differs, and what times of day to use for car and public transport.

## Facts extracted by Claude

`facts.py` holds the schema and the quote check, and `test_facts.py` the tests. Each fact has a value, an exact quote, a source and a confidence level.

The schema describes homes in general, not what one search asks for. Facts only relevant to some home types, such as lift and floor for apartments, should be added as type-specific groups when that type is supported.

### Garage and carport

Decided: whether there is one, number of cars, integrated with the house or not, and closed or open.

- `covered_parking` is a list, since a home can have both a garage and a carport.
- `enclosure`: closed (garage) or open (carport).
- `placement`: integrated (inside the house), attached (shares a wall) or freestanding.
- `has_covered_parking` is false only if the source says there is none. If it isn't mentioned, the value is null.
- `ev_charger` is a proposed addition.
- Cross-check against BBR, which registers garages and carports. If they disagree, show both.

### Checking and retrying

1. Validate the reply against the schema.
2. Check that each text quote is in its source. Differences in case, whitespace, dashes and quotation marks are ignored.
3. For each rejected fact, send Claude the failed quote and the three closest passages by edit distance, together with the source text. Accepted facts are not sent again and must not change.
4. Claude gives a correct quote, corrects the value, or sets the fact to null.
5. Check again. Proposed: at most two retries, then store the fact as null and mark it "unverified".
6. Store every attempt, so the rejection rate can be measured per field.

A real quote can still fail to support the value, and showing similar passages makes that more likely. So also:

- For numbers and years, check in code that the number, as a digit or a Danish word, is in the quote.
- For categories, measure accuracy on labelled listings.
- Give extra weight in the review to facts that passed only after a retry.

Photos have no quote. They need a photo number and are shown as less certain.

### Running Claude

Use the Claude Code CLI behind one `extract()` function:

```
claude -p "..." --output-format json --json-schema '...'
```

- Read `structured_output` from the reply, and check `is_error` and that the field exists.
- Don't pass `--bare`: it needs an API key. The docs say it will become the default for `-p`, so pin the CLI version and check this when upgrading.
- Listing text is untrusted. Run extraction without tools, and treat instructions in a listing as text.
- Store schema version, prompt version and model with each result.
- To verify first: that the CLI accepts the nested schema Pydantic generates.

## Listing sources

Decided: saved-search emails are too weak as the main source.

There is no open API for homes for sale in Denmark. What was found in December 2026:

| Source | Coverage | Access |
|---|---|---|
| Boligsiden data feed | All homes on the market, reported directly by the agents | Sold, by API or FTP. Price on request. Written for businesses, so ask whether private use is possible. |
| Boliga data, through BoIQ | Large national portal | Sold, by API or database extract. Price on request. |
| Boligsiden's website and its internal API | As above | Automated collection forbidden without a written agreement. robots.txt blocks `/api/` and `/resultat/`. |
| Boliga's website and its internal API | As above | Data is for private use, but the terms require written permission for automated access. |
| Third-party scrapers of both | As above | Resell the same access. They don't provide permission. |
| Estate agents' own sites | One chain each | The most open route. See the next table. |

Proposed:

1. Put every source behind one interface, so the rest of the tool doesn't depend on which one is used:

   ```python
   class ListingSource(Protocol):
       name: str
       def search(self, area: Area) -> Iterable[ListingRef]: ...
       def fetch(self, ref: ListingRef) -> RawListing: ...
   ```

2. Start with the agents' own sites, one adapter per website platform rather than per agent. Begin with home, whose sitemap has everything needed for a first version.
3. Ask Boligsiden and BoIQ for a price or permission in parallel. One full feed would replace all the adapters.
4. Match the same home across sources by its address ID, and keep each source's own values.
5. Add an importer: the user opens a listing, or a list of results, and sends the page to the tool with a browser button.

### Estate agents' sites

Decided: include as many agents as possible, small ones too, such as Lilienhoff and Lokalt Liebhaveri.

robots.txt as read in December 2026, partly from stored copies. Read it again before building, and on every run.

| Chain | Share of sales, 2023 | robots.txt for general crawlers | Terms |
|---|---|---|---|
| home | 13.5% | No restrictions. Separate sitemap for listings, with last-changed dates. | None found yet. Check. |
| Nybolig | 18.9% | Search results with parameters blocked. Has a sitemap. | None found yet. Check. |
| danbolig | 13.1% | Listings not blocked. Has a sitemap. | None found yet. Check. |
| EDC | 19.1% | Listings not blocked. Has a sitemap. | Personal, non-commercial downloads allowed, but text and data mining is prohibited. **Ask first.** |
| Estate | Not known | Listings not blocked. Has a sitemap. | Not checked. |
| RealMæglerne | Not known | Only PDF files blocked. No sitemap listed, so finding listings needs another way. | Not checked. |
| LokalBolig | Not known | Listings not blocked, but `/datapolitik` is. Has a sitemap. | Read the data policy by hand. |
| Lilienhoff | Not known | Listings not blocked. Some bots are blocked by name, others allowed by name. Has a sitemap with address and postcode in each link. | None on the front page. Check "Generel information". |
| Lokalt Liebhaveri (East Jutland) | Not known | Almost the same file as Lilienhoff. Also blocks BoligmarkedetBot, the crawler of another housing site, so ask before collecting. Has a sitemap with address and postcode in each link. | None on the front page. Check "Generel information". |

The four largest chains had about 65% of sales in 2023, and the share varies a lot by area. The page must say which chains a search covers, so that missing homes aren't mistaken for no homes.

#### Many agents without many adapters

Denmark has about 1,075 companies registered as estate agents, including commercial agents and individual chain offices. Writing code for each is not realistic, but many share a website supplier: C&B says it has built more than 300 agent sites and Mindworking more than 200.

Proposed, in this order:

1. **Agent directory.** One row per agent website: name, company number, website, platform, areas, robots.txt result, terms (allowed, unclear, prohibited, permission given), date checked, status. Build it from the company register and agents' association lists, and let users add a website.
2. **Generic adapter.** Reads robots.txt, finds listings in the sitemap from an address pattern, and reads structured data in the page. A new agent then needs settings, not code:

   ```yaml
   - name: Lilienhoff
     website: https://www.lilienhoff.dk
     sitemap: /sitemap.xml
     listing_pattern: "/liebhaver/{id}/{address}/"
     change_check: content      # the sitemap dates can't be trusted here
     terms: unclear
     enabled: false
   - name: Lokalt Liebhaveri
     website: https://lokaltliebhaveri.dk
     sitemap: /sitemap.xml
     listing_pattern: "/ejendom/{id}/{address}/"
     skip: ["/diskret-sag/"]     # private sales without an address
     change_check: content
     terms: unclear
     enabled: false
   ```

3. **Platform adapters** for C&B and Mindworking sites, if the generic one isn't enough. Lilienhoff and Lokalt Liebhaveri support this: both link to a Mindworking customer portal and have near-identical robots.txt files and similar sitemaps. To verify: that their listing pages also share a structure.
4. **Own adapter** only for large chains that need one.
5. **Claude fallback** for price, area and similar on sites without structured data. This is an exception to "Claude never supplies price", so the value needs a checked quote and is marked as read by Claude.

Adding an agent: Claude Code reads robots.txt and the sitemap and drafts the settings. A person reads the terms and approves the agent. Then the settings are tested on five listings and `enabled` is set to true. No listings are fetched before approval.

- In some sitemaps nearly every listing has today's date, as with Lilienhoff. Then compare content, and fetch each listing at most every few days instead of daily.
- Sitemaps can include sold homes. Lokalt Liebhaveri has several hundred listing links but about 30-40 homes for sale. Read the status on the page.
- The same home can be listed by two agents. Match on address ID.
- Choose agents by where the user searches: enable those active in the search area first.

Measuring coverage: count homes per postcode and compare by hand with the number a portal shows, for a few postcodes a month. Show the result as "about X% of homes in this area". Don't automate the portal side without permission.

#### EDC as an index of the whole market

EDC says its site shows all homes for sale, including those with other agents. For those it shows type, address, rooms, area and price, but not which agent has the home. The link goes through Boligsiden. EDC's own homes have full pages.

This makes EDC valuable in two ways: as an index of which homes exist, and as a real measure of coverage. It replaces the hand count above if permission is given.

How it would be used:

1. Read the result lists for the areas in saved searches, to get address, price, area and rooms.
2. Match each address with homes already found on agents' own sites.
3. Homes without a match are shown as "found, details missing", with a link for the user. They can be filtered on the basic fields.
4. Get details from the agent's own site, never by following the Boligsiden link automatically.

Permission:

- EDC allows downloads for personal, non-commercial use, but reserves text and data mining and requires a written agreement for it. Whether a daily automatic index falls under that is unclear, so ask EDC, and describe the index and Claude's reading of EDC's own homes as two separate requests.
- Other agents' homes seem to come from Boligsiden, whose policy forbids automated collection from its site and "related services". The policy doesn't say whether this covers EDC's pages. Ask EDC whether they can give permission for that part.
- Build it as its own source, `edc_index`, switched off until there is an answer.
- Until then: the user opens an EDC result list in the browser and sends the visible page to the tool with the import button. One postcode is usually a few pages. The tool must not turn pages by itself.

#### How to collect

1. Read the sitemap once a day, or at most once an hour where an instant alert needs it. Ask only for changes when the site supports it. Never crawl search pages.
2. Open only listings that are new or changed since last time, and only in areas used by a saved search. home's addresses contain the postcode, so this can be decided without opening the page.
3. A listing that disappears from the sitemap is marked "gone", not "sold".
4. Read structured data in the page (such as JSON-LD) if there is any, before parsing HTML. Fields the page doesn't state are null.
5. One request at a time with a pause of a few seconds, a user agent with contact details, and caching. Stop on 403, 429 or a bot check, and don't work around it.
6. Keep the tool private. Link to photos and listings instead of republishing them.
7. Test each adapter against saved pages, and raise an alert when a run finds far fewer listings than usual.

Rules for any source: follow its terms, keep the request rate low, identify the tool honestly, and never bypass bot protection.

Open: the terms for each agent, whether EDC gives permission, and what a full feed costs. The legal position on collecting listings is unsettled in Denmark. An appeal court lifted a temporary ban in a rental-listing case in May 2026, but that was not a final ruling.

## Public data

Decided: we build our own integrations in Python, directly against the official services.

| Integration | Gives | Service | Access |
|---|---|---|---|
| `addresses` | Address ID, coordinates | Adressevælgeren | Open, with a shared token. User management expected in late 2026 or early 2027. |
| `property` | Property number (BFE), parcel, plot size | Datafordeler: DAR and MAT | Free API key |
| `buildings` | Area, build year, use, heating, garages, outbuildings | Datafordeler: BBR | Same key |
| `valuation` | Public valuations and history | Datafordeler: VUR | Same key |
| `plans` | Local plans and proposals, zone, noise, flood or erosion risk, groundwater, sewer, heat supply | Plandata.dk, WFS | Open |
| `soil` | Soil contamination on the plot and nearby | Danmarks Miljøportal, WFS | Open |
| `heritage` | Listed buildings, preservation value | FBB, WFS | Open |

Not built: official sale prices (needs MitID Erhverv and approval), energy labels (needs an agreement) and the land registry. Names and other details of private owners are never requested.

### Design

- One module per integration behind a shared interface:

  ```python
  class PublicSource(Protocol):
      name: str
      credit: str                      # shown wherever the data is shown
      def lookup(self, home: HomeIds) -> Found | NotFound | Unavailable: ...
  ```

- `NotFound` means the service answered that there is nothing. `Unavailable` means it didn't answer, or access is missing. The page must never show the second as the first.
- Shared code for the Datafordeler: key, queries, paging, retries with increasing pauses, and cache.
- Cache every answer with its date. Proposed: 30 days for buildings and valuations, 7 days for plans and environment, and a fresh lookup for homes someone follows.
- Look up only homes that match a search or are followed, not every listing.
- Keep the API key in a local file outside the repository. Never log it, including as part of a web address.
- Test each integration against saved replies. A separate test calls the real service for a few fixed addresses, so changes on their side are noticed.
- If register data and the listing disagree, such as on area, show both.

### Build order

1. `addresses`, because everything else needs it, including matching the same home across agents.
2. `property` and `buildings`.
3. `plans` and `soil`, which need only coordinates and no key.
4. `valuation` and `heritage`.

### Known traps

Found while researching, to be confirmed against the official documentation before use:

- DAWA was due to close on 1 October 2026. Many examples online still use it.
- Datafordeler's GraphQL can't list its own fields, only accepts an API key made for an "IT-system", and new keys take about 15 minutes to work.
- An apartment has its own property number, but its building belongs to the parent property.
- One address can have several buildings, and a garage often has no address. Find it through the plot.
- Skip buildings in BBR that are marked as historical or registered by mistake.
- Look up plans at the building's coordinates, not the address point by the road, and by exact point rather than a surrounding box, which also catches neighbouring plans.
- Danish services use the coordinate system EPSG:25832. Convert to WGS84 only for the map.
- An address search can return a neighbour or the same street in another town. Check street, number, floor, door and postcode, and flag anything that isn't exact.

## Other data sources

| Data | Source | Notes |
|---|---|---|
| Listings | See "Listing sources" | Start with the estate agents' own sites. |
| Addresses, buildings, valuations, plans, environment | Own integrations | See "Public data". |
| Nearby sales | Open | Official sale prices need company access. Ask about sold homes together with the feed from Boligsiden or BoIQ. |
| Energy label | The listing | The official source needs an agreement. |
| Bike, car, walking | OpenStreetMap with Valhalla or OSRM | Can run locally. |
| Public transport | Rejseplanen API 2.0 | Apply for access. 50,000 free non-commercial calls a month. |
| Shops, parks, playgrounds | OpenStreetMap | |
| Schools | Institution register (STIL) for addresses, Uddannelsesstatistik.dk for results | Show results against the socioeconomic reference, not only grades. |
| Daycare | Dagtilbudsregisteret (dagtilbudsregister.stil.dk), which has an export web service. Key figures from Dagtilbudsportalen | Free to use. Institution-level staffing figures cover municipal and self-governing daycare, not private. |
| School districts | Open | Districts are set by each municipality. Find a national source, or show nearby schools where there is none. |

## Web page

Proposed: FastAPI, SQLite, React and MapLibre.

- **Searches:** create, edit, copy and switch between searches.
- **Map and list:** homes in the chosen search, coloured by score. Quick filters on any field in the registry.
- **House page:** facts with their quotes, public data with warnings and source credits, price history, monthly cost, routes, schools and shops.
- **Alerts:** set up email alerts for a search, follow a home, and see past events.
- **Compare:** two to four homes side by side.
- **Ratings:** each person in a search rates homes separately.

Open: only on one computer, or also on phones. Phones need hosting and a login.

## Milestones

1. **Useful without Claude:** the listing source interface with the generic adapter set up for home and Lilienhoff, the agent directory, the `addresses` integration, database, field registry, saved searches, cost calculation and a simple list. Test with at least two very different searches, such as an apartment in Aarhus and a house in rural Funen.
2. **Alerts:** events, instant and daily alerts by email, and the event list. Test with recorded pages: new home, price drop, home gone, source down, failed delivery.
3. **Public data:** `property`, `buildings`, `plans` and `soil`, then `valuation` and `heritage`.
4. **More agents:** Nybolig, danbolig and Estate, then the small agents active in the first search areas. Import EDC result lists by hand, or use `edc_index` if EDC agrees, and measure coverage.
5. **Extraction:** `extract()`, quote check, retries, and about 30 listings labelled by hand, from different areas and home types. Report accuracy per field.
6. **Travel:** fixed and automatic places (closest first), trips, routing and weekly time.
7. **Web page:** map, house page and comparison.
8. **Neighbourhood:** school and daycare figures, `choose: best`, shops and parks.
9. **Claude agent:** MCP tools such as `search_listings`, `get_comparables` (if sale prices are available) and `calc_affordability`.

Not now: price prediction and multi-agent setups.

## First session in Claude Code

1. Read this file and `facts.py`, and run the tests.
2. Read the boligvagten code named under "Existing projects".
3. Ask about the open questions that affect milestone 1.
4. Write a short `CLAUDE.md` with commands, conventions and the principles above.
5. Plan milestone 1 and wait for approval before building.
