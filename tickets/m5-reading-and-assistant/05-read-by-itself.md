# 05: Read homes without a press

**What to build:** The tool reads homes by itself, up to a daily limit.

**Blocked by:** m5-04

**Status:** ready-for-agent

- [ ] It is off until the user switches it on for a search
- [ ] It reads unread homes that fit the hard limits. The home with the highest best score comes first, because the plain score is low for a home that we know little about
- [ ] It stops at the daily limit of the settings, and at the limit of the subscription. The page says how many homes wait
- [ ] It reads after a collection, and never delays one
- [ ] A home whose text changed waits again
- [ ] The user sees how many homes were read today, and can stop it
