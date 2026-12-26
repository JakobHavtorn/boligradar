# 08: Group and compare homes

**What to build:** The user groups the homes by region or by a field, and sees the groups side by side with their medians and best homes.

**Blocked by:** m2-06

**Status:** needs-detail

The rules are in the spec, under "Grouping and comparing regions". The prototype has a grouped table and a compare view.

- [ ] The table and the compare view group by region, and by any yes/no, category or range field
- [ ] Homes with an unknown value form their own group
- [ ] Each group shows the number of matches, the median price per m² and the median monthly cost, and for how many homes each median is known
- [ ] A home inside two regions counts in both groups, but appears once in an ungrouped list
- [ ] A new field compares the price per m² with similar homes nearby, and names how many homes it is based on. With too few, it is unknown

To decide before the start: what counts as "similar" and "nearby", and how few homes are too few.
