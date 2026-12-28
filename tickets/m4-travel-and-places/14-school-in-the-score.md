# 14: Let a search use the school of a home

**What to build:** A field "School of the district" that a search can use as a wish or a limit. It says how the pupils of that school do, compared with what one would expect.

**Blocked by:** m4-08, m4-09, m4-13

**Status:** needs-detail. We do not know yet whether the statistics service gives figures for one school. Ticket 08 has the steps for the user

The user wants the score of a home to take the school into account. Grades alone mostly tell who lives in the area, and the price of the home already holds that. So the comparison with the socioeconomic reference counts most.

The user chose these weights as a start on 28 December 2026. Look at them again when the real figures are known. They stand in one place in the code, so that a change is easy:

| Part | Weight | Better when |
|---|---|---|
| Grades of the 9th grade, minus the socioeconomic reference | 60% | Higher |
| Well-being of the pupils | 25% | Higher |
| Absence of the pupils | 15% | Lower |

The number:

- [ ] Each part becomes a place from 0 to 100 among all public schools of the country with that figure. The field is the weighted average of the parts
- [ ] Each part is the average of up to 3 school years, because one class changes a small school a lot. The page names the years
- [ ] The comparison with the reference is uncertain. When the ministry says that the difference is not significant, it counts as no difference
- [ ] The three parts are fields of their own too, so that a search can use only one of them

What is missing:

- [ ] Without the comparison, the field is unknown. When only well-being or absence is missing, the others count, and the page says so
- [ ] A school without a 9th grade has no comparison. When its pupils move on to a known school, the page can name that one, but its figures never count as those of the first school
- [ ] A home without a known district, or a school that we cannot match by its official number, is unknown. Unknown is never "bad", and `if_unknown` works as for other fields

In the search and on the page:

- [ ] The field belongs to the group "location". No search has it until the user adds it
- [ ] The page shows the parts, the years and the source beside the number, and says that it is our own calculation and no official rating
- [ ] It says that districts can change, and that a family can choose another school when there is room
- [ ] The words describe the figures. Nothing calls a school good or bad, as in ticket 09
- [ ] No model supplies or changes any of these numbers
- [ ] Tests use invented schools
- [ ] For 5 public schools, somebody has compared the parts with the official page
