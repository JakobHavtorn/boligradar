# 06: Show figures about schools and daycare

**What to build:** Each school and daycare that the page names shows official figures, and an automatic place can use them.

**Blocked by:** m4-05

**Status:** needs-detail

Checked in the night to 28 December 2026: all systems of STIL answered "Systemet er pt. lukket". So we do not know their answers yet. From its published documents we know this:

- [Dagtilbudsregisteret](https://dagtilbudsregister.stil.dk) is free for everyone, and has an export web service.
- The institution register has schools with coordinates.
- The [statistics service](https://api.uddannelsesstatistik.dk) has well-being, grades and staffing. It needs a free key, which a person makes after registering.

To find out first:

- Do the two registers answer without a key, and may a program ask them? What do they say about each institution?
- Does the statistics service have figures for one school and one daycare, with their numbers?
- Can we match an institution to a place in OpenStreetMap by position and name? For how many?

Then:

- [ ] Schools and daycares come from the registers, with their official numbers. OpenStreetMap fills in only when the registers do not answer
- [ ] A school shows its type and the grades that it has, so that a school for adults or for special needs is not "the nearest school"
- [ ] With a key: well-being, and results against the socioeconomic reference, each with its source and year. Nothing calls a school good or bad
- [ ] An automatic place can be "the best within a time", by one named figure, and can have a lowest value for it. Nearly equal places are ties, and the shorter trip wins
- [ ] A place without figures is never treated as bad. The page lists it apart
- [ ] No match says so, and the trip is unknown
- [ ] Without a key, all of this works with position, type and grades alone
- [ ] If a source does not answer or its terms forbid programs, this ticket says so, and the parts that need it stay out
