# 06: Read the photos

**What to build:** The model reads the photos when the text leaves a wanted fact open.

**Blocked by:** m5-04

**Status:** ready-for-agent

- [ ] The readers of the listing pages also store the addresses of the photos. The floor plan is marked when the page says which photo it is
- [ ] Photos are downloaded only for a home that is being read, with the rules for collecting: `robots.txt`, one at a time, a pause, and a stop on a refusal
- [ ] The files are made smaller before they are sent. They stay on this computer, and go away when the home has been gone for a while
- [ ] Only facts that are still missing are asked, and only those that a photo can show: garage placement, the state of kitchen, bathroom and roof, open kitchen, light, view, balcony, floor plan
- [ ] Each such fact names its photo. The page shows the photo beside it, and calls the fact less certain
- [ ] The floor plan gives the layout: where the bedrooms are, and whether everything is on one floor
- [ ] A fact from a photo never replaces one from a text
- [ ] The number of photos for each home has a limit in the settings
- [ ] Persons in photos are never described
