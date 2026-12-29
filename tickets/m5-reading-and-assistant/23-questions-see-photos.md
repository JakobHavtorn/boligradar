# 23: A question can look at the photos

**What to build:** "Ask about this home" can look at the photos and floor plans of the listing, when the question needs it.

**Blocked by:** m5-10, m5-06

**Status:** done

- [x] The model gets a list of the photos first, and then only the pictures that it chooses, at most 6 at a time and at most `photos_per_home` for a question
- [x] A part of an answer that rests on a photo shows that photo, as less certain than a text
- [x] A photo that the model did not get proves nothing, and the part says so
- [x] Visualisations prove nothing. What no photo shows is unknown
- [x] The program with the tools and the server take turns at the sites of the photos, and share a refusal
- [x] With `photos_per_home = 0`, no photo goes out
