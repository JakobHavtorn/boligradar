# 05: Read homes without a press

**What to build:** The tool reads homes by itself, up to a daily limit.

**Blocked by:** m5-04

**Status:** done

- [x] It is on for each search while the model is on, and the user can switch it off for a search. The household asked for this on 29 December 2026. Before, it was off until the user switched it on
- [x] It reads unread homes that fit the hard limits. The home with the highest best score comes first, because the plain score is low for a home that we know little about
- [x] It stops at the daily limit of the settings, and at the limit of the subscription. The page says how many homes wait
- [x] It reads after a collection, and never delays one
- [x] A home whose text changed waits again
- [x] When the daily limit is reached, a button allows as many homes again, for that day only
- [x] The user sees how many homes were read today, and can stop it
