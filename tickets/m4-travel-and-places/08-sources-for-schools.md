# 08: Find out what the registers of schools and daycare give

**What to build:** A written answer: which official figures can we get, and may we?

**Blocked by:** nothing

**Status:** ready-for-agent

Checked twice in the night to 28 December 2026, last at 05:50: all systems of STIL answered "Systemet er pt. lukket". From its published documents we know this:

- [Dagtilbudsregisteret](https://dagtilbudsregister.stil.dk) is free for everyone, and has an export web service.
- The institution register has schools with coordinates.
- The [statistics service](https://api.uddannelsesstatistik.dk) has well-being, grades and staffing. It needs a free key, which a person makes after registering.

- [ ] Do the two registers answer without a key, and may a program ask them? What do they say about each institution?
- [ ] Does the statistics service have figures for one school and one daycare, with their numbers?
- [ ] Can we match an institution to a place in OpenStreetMap by position and name? For how many?
- [ ] The answers stand in this ticket, and ticket 09 gets its criteria from them, or is closed
