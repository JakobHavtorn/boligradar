# 08: Group and compare homes

**What to build:** The user groups the homes by region or by a field, and sees the groups side by side with their medians and best homes. A new field compares the price of a home with similar homes nearby.

**Blocked by:** m2-06

**Status:** needs-detail

This is a proposal. The household has to agree with it before the start. The picture has invented homes:

![Draft of the compare view](08-draft.png)

## The view

- "Compare" stands beside "Map" and "Table". "Compare by" offers the regions, and each yes/no, category or range field.
- A group has a column, with at most 4 columns beside each other. More groups stand in rows below.
- The bars of one median have the same scale in all columns, so that the user can compare them at a glance.
- Each column shows the best 3 homes in the order of the search, as in the list beside the map.

- [ ] The compare view and the table group by region, and by any yes/no, category or range field
- [ ] A range field has at most 4 groups with round borders. The user can change the borders
- [ ] Homes with an unknown value form their own group
- [ ] Each group shows the number of matches, the median price per m², the median monthly cost and the median living area, and for how many homes each median is known
- [ ] A median that is known for fewer than 3 homes is not shown
- [ ] A home inside two regions counts in both groups, but appears once in an ungrouped list

## The price beside similar homes

The proposal: **similar** homes have the same type and a living area within 25%. **Nearby** is within 2 km. With **fewer than 5** such homes, the value is unknown.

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

- [ ] The field "Price beside similar homes" is a percentage, below or above. A search can use it as a limit or a wish, and can sort by it
- [ ] The page names how many homes the value is based on, and shows them on request
- [ ] The comparison uses all collected homes for sale, not only those that fit the search
- [ ] With too few similar homes, the value is unknown, and the page says how many there are
- [ ] The page never calls a home cheap or a bargain

To decide before the start:

1. Is the rule for "similar" and "nearby" good enough, or is the postcode median enough?
2. Does the picture show what you want to compare? Which numbers are missing?
