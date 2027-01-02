# 06: Mark a home that the seller's own site no longer shows

**What to build:** When an index lists a home, but the site of its seller has no page for it in two complete runs in a row, the home gets the mark "Perhaps no longer for sale". Each search chooses what to do with such homes: show them with a mark, show them, or hide them.

**Blocked by:** None

**Status:** done

## Why

An index, such as danbolig or home, also lists the homes of other agents. It can go on listing a home after its seller has taken it off the market. In one real data folder, danbolig still listed a home of Nybolig on 31 December. Nybolig had taken it off the market on 4 December.

Boligradar trusts the index: `HomeStore.mark_gone` ends a listing only when a complete run of its index no longer finds it. It already asks the seller's site for its page: `read_pages.py` reads the page of each entry that has none, in each run. When the site has no page, the run only warns: "The site of Nybolig has no page for 1 home". It does not say which home, and the home stays for sale.

The seller's own site is the better witness. When it has no page for a home, and it has pages for the seller's other homes, the home is probably sold or withdrawn.

## Design

- **Store each miss:** `read_pages.py` stores, for the listing of the index, that the seller's site had no page for it in this run, with the time. Give the listing a count of misses in a row, and the time of the first. A page that the site gives ends the count.
- **What counts as a miss:** only `reader.read(ref)` that returns None. A refusal, an error, or a site that stopped after failures says nothing, and the count stays as it is. A reader that is switched off says nothing either.
- **The mark:** a home for sale whose listings of an index all have 2 misses or more in a row, and that has no listing of its seller, is "Perhaps no longer for sale". The page of the home says why, in one line: "Nybolig's site has no page for this home since 29 December. danbolig still lists it."
- **It is not a status:** the home stays `for_sale`, and its price history shows nothing. Only an index that no longer lists it ends it, as today. When the seller's page appears, the mark goes, and the page is read as usual.
- **The warning of the run names the homes:** "The site of Nybolig has no page for 1 home: Skovvej 1, 8000". Use the street and the postcode, as the page of the home shows them.
- **A choice for each search,** beside the choices for unknown values: "Homes that are perhaps no longer for sale: show with a mark, show, hide". The default is "show with a mark". The mark uses the style of the other marks in the list and on the map, with a text for screen readers.
- **The score** does not change. The mark is about whether one can buy the home, not about the home.
- **Words:** in English and Danish, such as "Perhaps no longer for sale" and "Måske ikke længere til salg".
- **A migration** adds the count of misses and the time of the first to `listings`.

## Acceptance criteria

- [x] `read_pages.py` stores a miss for each entry whose seller's site has no page, and ends the count when the page is there. Errors and refusals do not count
- [x] A home gets the mark after 2 misses in a row on each of its listings of an index, when no listing of its seller is there
- [x] The page of the home names the seller, the date of the first miss, and the index that still lists it
- [x] The mark goes away when the seller's page is found. The home keeps the status `for_sale` the whole time
- [x] The warning of a run names the homes without a page
- [x] Each search chooses "show with a mark", "show" or "hide" for such homes, with "show with a mark" as the default. The list, the cards and the map follow the choice
- [x] The mark has words for screen readers, and the choice works by keyboard
- [x] The texts are in English and Danish
- [x] Tests use invented homes and invented pages of the sites. No test calls a real source

Found while building:

- The count of misses, the day of the first and the site that missed all stand on the listing of the index, not on the seller's, which only a found page creates. A new seller starts the count again.
- A seller that still lists the home itself, through its own result list or a page that we have read, says that it is for sale, so such a home gets no mark. That is why the demo now takes a whole home off the chain's site: pages go missing only for homes that the chain's own result list still shows.
- The field of the search is `perhaps_gone` with the values `mark`, `show` and `hide`, beside `if_unknown` in `Search`. The homes stay in `considered` only when the search shows them, so a hidden home is also out of the distributions and the limit counts.
- On the map, a marked home draws as a pale pin, with a line in the corner of the map that says so. The house page names the seller, the day and the indexes in one line under the seller.
