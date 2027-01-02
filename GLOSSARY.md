# Glossary

The terms of Boligradar, with the one Danish term for each. Both languages of the page use these terms.

"Agent" always means an estate agent, except in `AGENTS.md` and the tickets, where it means a coding agent.

## Homes and sources

**Home** (_bolig_): One dwelling or plot. It can have several listings.
_Avoid_: property, house (a house is one type of home)

**Listing** (_annonce_): One source's page or record about a home.

**Source** (_kilde_): A website or service that we collect listings from.

**Index** (_boligportal_): A source that shows homes from many estate agents, usually with basic fields only.

**Estate agent** (_ejendomsmægler_): The person or firm that sells a home.

**Viewing** (_fremvisning_): A visit to a home that is for sale.

## The user's marks

**Tag** (_etiket_): A name that the user puts on homes, such as "View on Saturday". It belongs to the home in all searches.
_Avoid_: label (a label is the truth that a person states about a text or photos, to measure the model)

**Favourite** (_favorit_): A home with the tag that always exists. The page shows it as a star.

## Searches

**Search** (_søgning_): What a household looks for: regions, limits, wishes and a budget.

**Region** (_område_): A named area in a search.

**Limit** (_krav_): A rule that hides each home that breaks it.

**Wish** (_ønske_): A rule that only changes the order of the homes.

**Score** (_score_): How well a home fits the wishes of a search.

**Red flag** (_advarsel_): Something about a home that the household must look at before it buys.

## Values

**Field** (_felt_): A named value of a home, such as price or build year.

**Fact** (_oplysning_): A value that the model read from text or photos, with evidence.

**Unknown** (_ukendt_): No source states the value. Unknown is never "no".

## Money

**Budget** (_budget_): The cash, the loan and the cost a month that a household can pay.

**Cash** (_udbetaling_): The money that the household pays at once.

**Owner cost** (_ejerudgift_): What the owner of a home pays each month for tax, insurance and fees.

**Cost a month** (_månedlig udgift_): All that a home costs each month: owner cost, loan, heating, travel.

**Loan type** (_lånetype_): How the interest rate of a mortgage is set: fixed for the whole term, reset every few years (F1, F3, F5), or a short variable rate: DESTR or CIBOR. A search chooses one type.

**Interest-only period** (_afdragsfrihed_): Years in which the household pays interest and bidrag on a mortgage, but no principal. At most 10 years at the start of the mortgage.
_Avoid_: grace period

## Reports

**Condition report** (_tilstandsrapport_): The report of a building surveyor on the state of a home.

**Electrical report** (_elinstallationsrapport_): The report on the electrical installation of a home.

**Energy label** (_energimærke_): The rating of the energy use of a home, from A to G.

## The model

**Model** (_model_): The language model that reads texts and answers questions.

**Harness** (_harness_): The program that runs the model.

**Reading of a home** (_læsning_): One model task that reads all the texts and the photos of a home together, with the findings of its reports as evidence. What it found holds until its fingerprint changes.

**Evidence** (_bevis_): What a fact rests on: a quote of a text, a photo, or a finding of a report. A fact can rest on several, in any mix.

**Conflict** (_uenighed_): A fact whose sources disagree, such as a state that a photo shows and a year that a text states. The model states the conflict with the evidence on each side; code chooses none.

**Finding** (_fund_): What a model read in a report: a page, a topic, a grade and a quote. A local plan gives no findings; its rules say what may be built, not what the home is.
