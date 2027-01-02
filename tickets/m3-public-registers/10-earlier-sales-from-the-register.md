# 10: Get earlier sales from the ownership register

**What to build:** The tool fills in the earlier sales itself.

**Blocked by:** m3-09, m3-12, and an approval that only the user can get

**Status:** needs-detail. Blocked: nobody has applied for access. Checked again on 28 December 2026. Ticket 12 has the answers of 30 December 2026: ask the authority first, because a private person without a CVR number may get a way in 2027. The user chose this route on 2 January 2027: ask the authority first, before any registration or application

The register is Ejerfortegnelsen (EJF) on Datafordeler. Read on 28 December 2026:

- Everybody can apply for level 1, "også private aktører". It needs MitID Erhverv and OAuth: [terms of use](https://datafordeler.dk/vejledning/brugervilkaar/ejerfortegnelsen-ejf/). The licence is CC BY 4.0, with credit.
- `Handelsoplysninger` has the price and the date of the agreement. `Ejerskifte` connects it with the property number. Both are on the [list](https://confluence.kds.dk/pages/viewpage.action?pageId=216597509) that private users can apply for.
- An API key does not work for EJF. At least one IP address must be registered. Access lasts 2 years unless we ask for something else: [how to apply](https://confluence.kds.dk/spaces/DML/pages/299630597/Dataadgang+til+Ejerfortegnelsen).

What the user does, if they choose to:

- [ ] Has a company with a CVR number, such as an enkeltmandsvirksomhed. Ask Erhvervsstyrelsen or Skattestyrelsen first whether a company without real business can be registered. We could not confirm it
- [ ] Connects it to MitID Erhverv, creates an IT-system with OAuth, registers the IP address of the home, and applies for `Handelsoplysninger` and `Ejerskifte` only

What we build after the approval:

- [ ] The secret has a file of its own in the data folder. It is never logged
- [ ] The tool never asks for the names or addresses of owners
- [ ] When several properties were sold together, each one has the total price. The sale is marked, and not used in calculations. The same holds for sales in the family, when the register tells
- [ ] Sales that a person entered stay. A sale that is in both is shown once
- [ ] When the IP address has changed, the page says so and tells what to do
- [ ] Everything works without this access. It is off for users who do not have it
- [ ] Look at whether sold prices of similar homes nearby are possible, and write the answer in the spec

What is ready, so that this ticket is small after the approval:

- The table `sales` has the source of each sale. Entered sales have the source `by_hand`.
- `Sale.is_normal` keeps a sale out of the calculations.
- The property number of each home is stored.

We do not write a client before the approval. We could not test it, and the form of the answers can change until then.
