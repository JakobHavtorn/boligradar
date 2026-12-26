# 04: Estimate maintenance cost

**What to build:** The tool estimates yearly maintenance for each home from a small model that the user can tune, and the list shows it per month.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] The model is a list of components. Each takes known fields and returns a yearly amount and a reason
- [ ] The first components are a base rate per m² by home type and an addition by age
- [ ] The rates live in an editable settings file, with a comment that gives the source of each default
- [ ] A test adds a new component without changing existing code
- [ ] Missing build year or area gives an estimate that names what is missing, or no estimate, but never zero
- [ ] The result is marked as an estimate
