# 06: Read the photos

**What to build:** The model reads the photos when the text leaves a wanted fact open.

**Blocked by:** m5-04

**Status:** done

- [x] The readers of the listing pages also store the addresses of the photos. The floor plan is marked when the page says which photo it is
- [x] Photos are downloaded only for a home that is being read, with the rules for collecting: `robots.txt`, one at a time, a pause, and a stop on a refusal
- [x] The files are made smaller before they are sent. They stay on this computer, and go away when the home has been gone for a while
- [x] Only facts that are still missing are asked, and only those that a photo can show: garage placement, the state of kitchen, bathroom and roof, open kitchen, light, view, balcony, floor plan
- [x] Each such fact names its photo. The page shows the photo beside it, and calls the fact less certain
- [x] The floor plan gives the layout: where the bedrooms are, and whether everything is on one floor
- [x] A fact from a photo never replaces one from a text
- [x] The number of photos for each home has a limit in the settings
- [x] Persons in photos are never described

## Notes

- `mediaserver.prod.realequity.dk` has the photos of RealMæglerne and Byens Bolig. Its `robots.txt` refuses all programs. Boligradar stores the addresses, gets no photo there, and says why.
- The floor plans of LokalBolig are drawings in SVG, which the model cannot read. They are left out.
- On one real home, `claude-haiku-5-5` gave 8 facts from 9 photos in 10 s for $0.004. `claude-opus-5-5` gave 7 facts for $0.13. Both agree with the photos in a first look. Ticket 16 measures this.
