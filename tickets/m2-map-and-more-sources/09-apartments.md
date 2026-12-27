# 09: Add apartments

**What to build:** A search can find ownership apartments (ejerlejligheder), with a monthly cost and fields that suit them.

**Blocked by:** m2-05, m2-10, m2-12, m2-13

**Status:** done

The user decided on 27 December 2026 that apartments belong to this milestone. The agent that built the ticket answered the open questions below. **To confirm** marks what the user should look at.

## Maintenance rate

59.25 kr. per m² of living area per year, for the inside of the home.

- **Source:** the notes to the calculator ["Eje, leje eller andel"](https://www.bolius.dk/hvad-kan-bedst-betale-sig-eje-leje-eller-andel-94674) of Bolius, updated on 31 October 2022. It sets aside 59.25 kr. per m² for the inside, "for both house and apartment".
- **What we leave out:** Bolius also counts 7,500 kr. per year for a new kitchen and bathroom. It counts 125 kr. per m² for the outside, also for an apartment, because the fee "in our experience does not cover large projects", such as a new roof. For an apartment of 80 m², these two are 17,500 kr. per year, on top of 4,740 kr.
- **Our assumptions:** the fee pays for the building, so the age of the building adds nothing. The rates for houses are lower than those of Bolius too, so both kinds of home are low in the same direction.
- **To confirm:** is the low rate right, or should the tool add the kitchen and bathroom, or a part for large projects? The user can change `apartment_per_m2` in the settings at any time.

## Owner cost and the fee to the association

By law the owner cost includes the fee, without heat, water and other consumption: [BEK 1413 of 30/11/2023](https://www.retsinformation.dk/api/pdf/240540), § 12. No page that we read splits the owner cost, so there is no arithmetic to check.

| Site | Apartment pages read by hand | What they say |
|---|---|---|
| danbolig | 6, of which 1 was no longer for sale | One total. One text says that the fee is a part of it |
| home | 7 | One total. Two texts say that water or heat was taken out of the fee before it was counted |
| Nybolig | 6 | One total, and no text about it |
| Estate | 3 | One total |
| EDC | 5 | One total |
| LokalBolig | 2 | One total. Consumption stands beside it, as its own number |

In the real check below, 11 of 55 texts write about the fee or the owner cost. Several say that water is not in the owner cost, because the association collects it with the fee. That fits the rule.

So the page never adds a fee, and says that the listing does not state it. `association_fee` is ready for a source that does. When a fee is higher than the owner cost, the page says that the two cannot be right.

## Loan of the association (fælleslån)

No page has a field for it, and none of the 55 texts of the real check mentions one. So we have not seen how a listing writes about it, and the words that the tool looks for are our own choice. By the same § 12, the payments on a debt that the buyer takes over outside the price belong in the owner cost. The debt itself then comes on top of the price.

- The page of each apartment has a line about the loan, beside the monthly cost. It says "not known", because no word about a loan is not the same as no loan.
- When the text of the listing writes about a loan of the association, the page quotes the sentence. A quote is no amount, so no total changes. Milestone 5 can read the amount from the text.
- **To confirm:** is a line on the page of the home enough, or should the list also mark apartments whose text names a loan?

We read § 12 in the [full text](https://www.retsinformation.dk/eli/lta/2023/1413) on 27 December 2026. It says: "Fællesudgifter til ejerforening indgår i ejerudgiften efter fradrag af forbrugsafhængige udgifter." It also counts the payments on a debt that the buyer takes over outside the price.

## Cooperative homes

Each site gives them a type of their own, and we read only the types for apartments. The spec has the names. In the results of danbolig for four postcodes, 78 apartments belong to home or Nybolig. Of these, 74 are in the seller's own sitemap of apartments, 4 are in none of its files that we looked at, and none is among the cooperative homes. All 14 cooperative homes of Nybolig there had the type `Andelsbolig`. A combined type with `Andelsbolig` in it is never an apartment.

LokalBolig also has "ideel anpart", a share of a building. We have not seen which type an index gives it. Such a home can be in the list as an apartment.

## Does not apply

- [x] The third answer beside "known" and "unknown". The spec has the rules under "Score"
- [x] A limit lets a home pass that it does not apply to. The other choice would hide every apartment as soon as the user wants a plot for a house. The box says how many homes the limit does not judge
- [x] A wish that does not apply gives its points to the other wishes of that home
- [x] The plot and the number of floors do not apply to an apartment, because the sites give those of the building. The floor, the lift and the fee do not apply to a house
- [x] LokalBolig shows that the plot of a terraced house belongs to its association. Then the plot does not apply, also when an index states one. Other agents do not show this, so a plot from them can still be the shared one

## Existing searches

- [x] A search names its home types. An empty list in an older search or file means houses and terraced houses, which were all types when it was saved. So no stored search changes, and the next new type cannot slip in either
- [x] The tool collects only the types that the searches in an area ask for. Without a search for apartments, there are no more requests and no more homes than before
- [x] A run remembers its types (migration 0014). The first run with apartments brings no news, and a run without them marks no apartment as gone

## The rest

- [x] The indexes and the pages of danbolig, home, Nybolig, Estate, EDC and LokalBolig give apartments
- [x] Two apartments in the same building are never combined. An address without floor and door is uncertain, also when two sources write the same. Only the same case number of the selling agent settles it
- [x] Maintenance uses a lower rate for apartments, because the association pays for the building
- [x] The page has the floor, the lift and the association fee when a source states them. A lift that is not named is unknown, and not "no"
- [x] On the map, the apartments of one building stand together. The list on that spot goes from the ground floor up, with floor, door and score

Changed while building:

- **Three more readers:** Estate, EDC and LokalBolig came while this ticket was built, so they are here too.
- **home's ground floor:** `address.floor` is empty there. The reader now takes the full address, also for houses.
- **Rebuilt:** danbolig's pages can have the row "Ombygget". The spec said that danbolig states no such year. The reader takes it now, so each page of danbolig is read once more. The same holds for home, whose text now has the conditions of the sale, and for LokalBolig.
- **Case numbers combine homes:** in the first real check, 26 of 79 homes were flagged as possible duplicates, because an index often leaves out the floor. The indexes write the same case number, so it now decides.
- **The page can say more than the index:** a page was rejected when only one side had the floor or the door. Now the case number and the house number must agree, and the floor and the door must not differ.
- **The building on the map:** the register does not have an address such as "1." when the floor has two doors. Then the tool asks for the house number, so that the home is on the map in its building.
- **Homes for rent:** danbolig's search has them too, without a price. They are left out.
- **Coverage and drawings** count only the types of the search.

Result on 27 December 2026, for one postcode in a new, empty database, with all sources on. EDC is off by default, and was on for this check:

| | Before the changes above | After |
|---|---|---|
| Apartments for sale | 79, one of them for rent | 66 |
| Shown by both indexes | 47 | 59 |
| Flagged as a possible duplicate | 26 | 2 |
| Known owner cost and monthly cost | 47 | 54 (82%) |
| Known floor | 65 | 65 |
| On the map | 70 | 66 |

| Seller | Apartments | Page read | Known owner cost |
|---|---|---|---|
| LokalBolig | 19 | 13 | 13 |
| Estate | 15 | 14 | 14 |
| home | 12 | 11 | 11 |
| Nybolig | 8 | 8 | 8 |
| danbolig | 5 | 5 | 5 |
| EDC | 4 | 3 | 3 |
| Unknown | 3 | 0 | 0 |

For 9 homes, the site of the seller has no page. The largest group on one spot has 5 apartments.

Not in this ticket: cooperative homes (milestone 6), and the heating of an apartment.
