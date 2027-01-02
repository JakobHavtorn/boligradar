# 19: Sentences stored before the change show in the chosen language

**What to build:** A sentence that the server stored before m8-18, such as a warning or a note, shows in the chosen language.

**Blocked by:** m8-18

**Status:** done

- [x] A migration turns each stored sentence of the server into its key and values. A sentence that it cannot read stays as it is
- [x] A test runs the migration on invented rows of each kind
- [x] A text that the model or the household wrote stays as it is
