# 08: Group and compare homes

**What to build:** The user sees groups of homes side by side with their medians and best homes, and picks single homes to see side by side. Two new fields compare the price of a home with similar homes nearby and with its postcode.

**Blocked by:** m2-06, m2-09

**Status:** done

The household decided on 27 December 2026: both comparisons of the price, all the medians below, 3 best homes in each group, and single homes from the start. The picture is a draft with invented homes. It does not have all the numbers yet:

![Draft of the compare view](08-draft.png)

## Groups beside each other

- "Compare" stands beside "Map" and "Table". "Compare by" offers the regions, and each yes/no, category or range field.
- A group has a column, with at most 4 columns beside each other. More groups stand in rows below.
- The bars of one number have the same scale in all columns, so that the user can compare them at a glance.
- Each column shows the best 3 homes in the order of the search, with a link to all.

- [x] The compare view and the table group by region, and by any yes/no, category or range field
- [x] A range field has at most 4 groups with round borders. The user can change the borders
- [x] Homes with an unknown value form their own group. So do homes to which the field does not apply
- [x] Each group shows how many of its homes fit the limits, such as "26 of 42 homes fit"
- [x] Each group shows the medians of the price per m², the price, the monthly cost, the living area, the plot and the days for sale, and for how many homes each one is known. A plot does not apply to apartments
- [x] A median that is known for fewer than 3 homes is not shown, and the page says why
- [x] A home inside two regions counts in both groups, but appears once in an ungrouped list

## Single homes beside each other

- The user picks 2 to 4 homes, in the list, the table, on the map or on the page of a home. The page keeps the choice while the user looks around.
- Each home has a column. The rows are the score with its groups, the costs with their parts, all fields, the notes and the ratings.

- [x] The user can pick a home and take it away again in each of these places, also by keyboard
- [x] The rows of the fields have the same order and names as on the page of a home
- [x] A row in which the homes differ stands out. The user can hide the rows in which they are equal
- [x] Unknown and "does not apply" look as they do elsewhere, and never count as equal to a value
- [x] The page does not mark a winner. The score of the search does that
- [x] The address of the view holds the choice, so that a reload or a bookmark comes back to it
- [x] On a narrow screen, the names of the rows stay in sight

## The price beside similar homes

Each home has two comparisons of its price per m²:

1. **Similar homes nearby:** the same type, a living area within 25%, and within 2 km.
2. **The postcode:** all homes in the postcode. Apartments are compared with apartments only, and houses and terraced houses with each other.

With **fewer than 5** other homes, a comparison is unknown.

We tried ten rules on 100 real homes for sale in two regions, on 27 December 2026. "Off by" is how far the price per m² of a typical home lies from the median of its similar homes. Lower means that the rule picks homes that are more alike.

| Rule | Homes with a value | Off by |
|---|---|---|
| Within 1 km, at least 5 | 45 | 13% |
| **Within 2 km, at least 5** | **79** | **15%** |
| Within 3 km, at least 5 | 83 | 16% |
| Within 2 km, all types, at least 5 | 91 | 17% |
| Within 2 km, build year within 25 years too, at least 5 | 78 | 15% |
| Only the median of the postcode | 100 | 18% |

- The build year does not improve the result, and we do not know it for many homes. So it is not in the rule.
- The gain over the median of the postcode is small. A home that lies 10% below similar homes is no bargain by itself. The page must not call it one.
- We compare asking prices of homes for sale now, because we have no sold prices. The page says so.

- [x] The fields "Price beside similar homes" and "Price beside the postcode" are percentages, below or above. A search can use them as a limit or a wish, and can sort by them
- [x] The page names how many homes a value is based on, and shows them on request
- [x] The comparison uses all homes for sale that a search asks for now, by type and area, also those that do not fit the search on the page. A stored home that no search asks for any more is never checked again, so its price can be old, and it is left out. A home that may be the same one is no other home
- [x] With too few similar homes, the value is unknown, and the page says how many there are
- [x] The page never calls a home cheap or a bargain

## Result

Checked on 27 December 2026 with a copy of a real database. It has 100 homes for sale, and a search asks for 87 of them now.

| | Homes |
|---|---|
| Price beside similar homes has a value | 78 of 87 |
| Too few similar homes | 9 of 87 |
| Price beside the postcode has a value | 87 of 87 |

- A row in which the value is unknown for all homes does not stand out, and it does not hide with the equal rows. We cannot tell whether the homes are equal there.
- With a single region, "Compare by" starts with the living area, because one region alone compares nothing.
- The picks belong to one search, and this computer keeps them until the user clears them.
